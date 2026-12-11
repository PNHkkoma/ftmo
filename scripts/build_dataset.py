"""Build real-history candidates using exactly the bounded live feature windows."""

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
from app.domain.enums import Decision
from app.domain.instruments import get_instrument
from app.ml.dataset import dataset_hash, load_bars, validate_bars
from app.ml.features import PRICE_COLUMNS, build_feature_batch, closed_bar_is_current
from app.ml.labels import physical_barrier_outcome
from app.ml.trade_costs import estimate_entry_cost_r
from app.strategy.entry_v2 import entry_aligned
from app.strategy.regime_v2 import classify
from app.strategy.setup_v2 import setup_direction


def _windows(array: np.ndarray, ends: np.ndarray, count: int) -> np.ndarray:
    return array[ends[:, None] - count + np.arange(count)[None, :]]


def research_session_allowed(timestamp: pd.Timestamp, symbol: str) -> bool:
    # Crypto is not constrained to the forex entry window. Only native bars
    # with a complete label horizon are used; historical holiday/session parity
    # is NOT proven by this OHLC research dataset.
    if symbol == "BTCUSD":
        return True
    return (timestamp.weekday() < 5 and 6 <= timestamp.hour < 17
            and not (timestamp.weekday() == 4 and timestamp.hour >= 14))


def _add_utc_minutes(value: pd.Timestamp, minutes: int) -> pd.Timestamp:
    """Explicit units avoid pandas 2.x scalar timedelta warnings on NumPy 2.5.

    Timestamp.value is UTC nanoseconds, so this also preserves any subsecond
    precision without converting through Python's microsecond datetime type.
    """
    stamp = pd.Timestamp(value)
    if stamp.tzinfo is None:
        raise ValueError("aware UTC timestamp required")
    utc_ns = np.datetime64(int(stamp.value), "ns")
    return pd.Timestamp(utc_ns + np.timedelta64(int(minutes), "m")).tz_localize("UTC")


def build_candidate_dataset(
    m15: pd.DataFrame,
    h1: pd.DataFrame,
    h4: pd.DataFrame,
    symbol: str,
    spread_pips: float | None = None,
    commission_pips: float = 0.0,
    slippage_pips: float = 0.1,
    tp_mult: float = 0.60,
    sl_mult: float = 0.45,
    max_bars: int = 32,
    batch_size: int = 128,
    commission_rate_per_side: float = 0.0,
) -> pd.DataFrame:
    instrument = get_instrument(symbol)
    if not 1 <= batch_size <= 512 or not 1 <= max_bars <= 96:
        raise ValueError("invalid batch size/label horizon")
    if not np.isfinite([commission_pips, slippage_pips, tp_mult, sl_mult, commission_rate_per_side]).all():
        raise ValueError("non-finite costs or barriers")
    if (min(commission_pips, slippage_pips) < 0 or min(tp_mult, sl_mult) <= 0
            or not 0 <= commission_rate_per_side <= .01):
        raise ValueError("invalid costs or barriers")
    for frame in (m15, h1, h4):
        validate_bars(frame)
        if not isinstance(frame.time.dtype, pd.DatetimeTZDtype):
            raise TypeError("normalized aware UTC history required")
    if min(len(m15), len(h1), len(h4)) < 300 or len(m15) < 500 + max_bars:
        raise ValueError(
            "INSUFFICIENT_HISTORY: need 500 M15 and 300 H1/H4 closed bars plus labels"
        )
    arrays = [frame[PRICE_COLUMNS].to_numpy(dtype=float) for frame in (m15, h1, h4)]
    times = [pd.DatetimeIndex(frame.time) for frame in (m15, h1, h4)]
    indexes = np.arange(499, len(m15) - max_bars)
    decisions = times[0][indexes] + pd.Timedelta(minutes=15)
    h1_ends = times[1].searchsorted(decisions - pd.Timedelta(hours=1), side="right")
    h4_ends = times[2].searchsorted(decisions - pd.Timedelta(hours=4), side="right")
    valid = (h1_ends >= 300) & (h4_ends >= 300)
    # searchsorted can still select an old bar after a feed outage.
    for timeframe, opens, ends in (("H1", times[1], h1_ends), ("H4", times[2], h4_ends)):
        valid &= closed_bar_is_current(opens[np.maximum(ends - 1, 0)], decisions, timeframe)
    indexes, decisions, h1_ends, h4_ends = (
        indexes[valid],
        decisions[valid],
        h1_ends[valid],
        h4_ends[valid],
    )
    records = []
    for begin in range(0, len(indexes), batch_size):
        idx = indexes[begin : begin + batch_size]
        dt = decisions[begin : begin + batch_size]
        end_h1, end_h4 = (
            h1_ends[begin : begin + batch_size],
            h4_ends[begin : begin + batch_size],
        )
        if spread_pips is None:
            if "spread_pips" not in m15:
                raise ValueError("HISTORICAL_SPREAD_REQUIRED")
            spreads = m15.spread_pips.to_numpy(dtype=float)[idx]
        else:
            spreads = np.full(len(idx), spread_pips)
        features = build_feature_batch(
            _windows(arrays[0], idx + 1, 500),
            _windows(arrays[1], end_h1, 300),
            _windows(arrays[2], end_h4, 300),
            dt,
            spreads,
            instrument.pip_size,
        )
        for row, index in enumerate(idx):
            timestamp = dt[row]
            values = features.iloc[row].to_dict()
            # Missing trading intervals cannot be treated as consecutive tradable bars.
            future_times = times[0][index + 1 : index + 1 + max_bars]
            if future_times[0] != timestamp or (
                future_times[-1] - future_times[0]
                != pd.Timedelta(minutes=15 * (max_bars - 1))
            ):
                continue
            if (
                spreads[row] <= 0
                or spreads[row] > instrument.max_spread_pips
                or values["spread_atr_ratio"] > 0.12
            ):
                continue
            if not research_session_allowed(timestamp, symbol):
                continue
            side = setup_direction(classify(values), values)
            if side == Decision.SKIP or not entry_aligned(side, values):
                continue
            future = arrays[0][index + 1 : index + 1 + max_bars]
            outcome = physical_barrier_outcome(
                future[:, 0],
                future[:, 1],
                future[:, 2],
                future[:, 3],
                float(future[0, 0]),
                values["m15_atr14"],
                side.value,
                tp_mult,
                sl_mult,
                max_bars,
                (spreads[row] + commission_pips + slippage_pips) * instrument.pip_size,
                commission_rate_per_side,
            )
            records.append(
                {
                    "timestamp": timestamp,
                    "symbol": symbol,
                    "side": side.value,
                    "side_buy": float(side == Decision.BUY),
                    "label": outcome.label.value,
                    "label_end": _add_utc_minutes(future_times[-1], 15),
                    "exit_time": _add_utc_minutes(
                        future_times[outcome.bars_held - 1], 15
                    ),
                    "decision_cost_r": estimate_entry_cost_r(
                        entry_price=float(arrays[0][index, 3]),
                        side=side.value,
                        atr=values["m15_atr14"],
                        tp_mult=tp_mult,
                        sl_mult=sl_mult,
                        fixed_cost_price=(spreads[row] + commission_pips + slippage_pips) * instrument.pip_size,
                        commission_rate_per_side=commission_rate_per_side,
                    ),
                    "gross_r": outcome.gross_r,
                    "net_r": outcome.net_r,
                    "cost_r": outcome.cost_r,
                    "bars_held": outcome.bars_held,
                    **values,
                }
            )
    if not records:
        raise ValueError(
            "NO_CANDIDATES: inspect history, spreads and closed-bar strategy filters"
        )
    return pd.DataFrame(records)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    for timeframe in ("m15", "h1", "h4"):
        parser.add_argument(f"--{timeframe}", type=Path, required=True)
    parser.add_argument(
        "--symbol", default="EURUSD", choices=["EURUSD", "USDJPY", "XAUUSD"]
    )
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--spread-pips", type=float)
    parser.add_argument("--commission-pips", type=float, default=0)
    parser.add_argument("--slippage-pips", type=float, default=0.1)
    parser.add_argument("--max-bars", type=int, default=32)
    parser.add_argument(
        "--round-trip-cost-pips",
        type=float,
        help="Legacy total cost; requires --spread-pips",
    )
    args = parser.parse_args()
    if args.round_trip_cost_pips is not None:
        if args.spread_pips is None or args.round_trip_cost_pips < args.spread_pips:
            parser.error("round-trip cost must be at least supplied spread")
        args.commission_pips = args.round_trip_cost_pips - args.spread_pips
        args.slippage_pips = 0
    paths = (args.m15, args.h1, args.h4)
    frame = build_candidate_dataset(
        *(load_bars(path) for path in paths),
        args.symbol,
        args.spread_pips,
        args.commission_pips,
        args.slippage_pips,
        max_bars=args.max_bars,
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    frame.to_parquet(args.output, index=False)
    print(
        json.dumps(
            {
                "output": str(args.output),
                "candidates": len(frame),
                "symbol": args.symbol,
                "input_hashes": {str(path): dataset_hash(path) for path in paths},
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
