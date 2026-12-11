"""Replay the rule-trial cost gate on the latest candidate holdout for each symbol.

The last closed M15 bid and its stored spread approximate the quote at decision time.
P&L uses unchanged OHLC labels and their recorded costs. Each symbol is replayed
independently, with a one-hour entry gap and no overlapping positions.
"""
import argparse
import json
import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from app.domain.enums import Decision
from app.domain.instruments import get_instrument
from app.ml.dataset import dataset_hash
from app.ml.split import purged_event_split
from app.risk.trial_costs import trial_cost_reserve_r

PROJECT = Path(__file__).resolve().parents[1]


def summarize(rows, allowed):
    next_entry = None
    returns = []
    for row, keep in zip(rows.itertuples(), allowed, strict=True):
        if not keep or (next_entry is not None and row.timestamp < next_entry):
            continue
        returns.append(float(row.net_r))
        next_entry = max(row.exit_time, row.timestamp + pd.Timedelta(hours=1))
    return {
        "trades": len(returns),
        "sum_net_r": round(sum(returns), 3),
        "net_win_pct": round(100 * sum(r > 0 for r in returns) / len(returns), 2) if returns else None,
    }


def replay_symbol(symbol, models_dir, processed_dir):
    instrument = get_instrument(symbol)
    files = sorted((models_dir / symbol / "challengers").glob("*/metadata.json"))
    if not files:
        raise ValueError(f"No challenger metadata for {symbol}")
    metadata = json.loads(files[-1].read_text(encoding="utf-8"))
    snapshot_id = files[-1].parent.name
    if metadata["model_id"] != snapshot_id or metadata["symbol"] != symbol:
        raise ValueError(f"Model and snapshot identity mismatch for {symbol}")
    snapshot = processed_dir / symbol / "snapshots" / snapshot_id
    candidates = snapshot / "candidates.parquet"
    if dataset_hash(candidates) != metadata["dataset_hash"]:
        raise ValueError(f"Candidate data hash mismatch for {symbol}")
    _, _, holdout = purged_event_split(pd.read_parquet(candidates).sort_values("timestamp"))
    if len(holdout) != metadata["metrics"]["holdout_rows"]:
        raise ValueError(f"Holdout size mismatch for {symbol}")
    close = pd.read_parquet(snapshot / "M15.parquet", columns=["time", "close"]).set_index("time").close
    bids = close.reindex(pd.DatetimeIndex(holdout.timestamp) - pd.Timedelta(minutes=15)).to_numpy()
    if not np.isfinite(bids).all() or (bids <= 0).any() or not np.isfinite(holdout.net_r).all():
        raise ValueError(f"Missing quote or outcome for {symbol}")
    tp = metadata["label_parameters"]["tp_mult"]
    sl = metadata["label_parameters"]["sl_mult"]
    keep = []
    for row, bid in zip(holdout.itertuples(), bids, strict=True):
        ask = bid + row.spread_pips * instrument.pip_size
        market = SimpleNamespace(symbol=symbol, bid=bid, ask=ask)
        stop, take = row.m15_atr14 * sl, row.m15_atr14 * tp
        keep.append(take / stop > trial_cost_reserve_r(market, Decision(row.side), stop, take))
    return {
        "symbol": symbol, "snapshot_id": snapshot_id,
        "from_utc": holdout.timestamp.min().isoformat(), "through_utc": holdout.label_end.max().isoformat(),
        "candidates": len(keep), "blocked": len(keep) - sum(map(bool, keep)),
        "before": summarize(holdout, np.ones(len(keep), dtype=bool)),
        "after": summarize(holdout, keep),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--models-dir", type=Path, default=PROJECT / "models")
    parser.add_argument("--processed-dir", type=Path, default=PROJECT / "data" / "processed")
    parser.add_argument("--symbols", nargs="+", default=["BTCUSD", "EURUSD", "USDJPY", "XAUUSD"])
    args = parser.parse_args()
    for symbol in args.symbols:
        print(json.dumps(replay_symbol(symbol.upper(), args.models_dir, args.processed_dir)))


if __name__ == "__main__":
    main()
