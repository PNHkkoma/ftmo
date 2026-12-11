"""Replay frozen candidate policies on identical chronological OHLC events."""
# ruff: noqa: E402 -- allow direct execution from the repository and the trainer container.
import argparse
import json
import os
import re
import sys
import tempfile
from collections import Counter
from datetime import timedelta
from pathlib import Path

import numpy as np
import pandas as pd

PROJECT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT / "backend"))
from app.domain.enums import Decision
from app.domain.instruments import get_instrument
from app.ml.dataset import dataset_hash
from app.ml.split import purged_event_split
from app.strategy.pullback import confirmed_pullback, cost_assumptions, pullback_cost_r

SYMBOLS = ("BTCUSD", "EURUSD", "USDJPY", "XAUUSD")
TZ = "Europe/Prague"


def load_symbol(data_dir, models_dir, symbol, status):
    model_id = status["model_id"]
    if not re.fullmatch(r"[\w-]+", model_id):
        raise ValueError("Invalid model ID")
    snapshot = data_dir / symbol / "snapshots" / model_id
    meta = json.loads((models_dir / symbol / "challengers" / model_id / "metadata.json").read_text())
    source = snapshot / "candidates.parquet"
    if meta["model_id"] != model_id or meta["symbol"] != symbol or dataset_hash(source) != meta["dataset_hash"]:
        raise ValueError(f"Candidate identity/hash mismatch: {symbol}")
    data = pd.read_parquet(source).sort_values("timestamp").reset_index(drop=True)
    _, calibration, test = purged_event_split(data)
    if (set(data.symbol) != {symbol} or len(test) != meta["metrics"]["holdout_rows"]
            or test.timestamp.min() != pd.Timestamp(meta["metrics"]["test_start"])):
        raise ValueError(f"Candidate holdout mismatch: {symbol}")
    bars = pd.read_parquet(snapshot / "M15.parquet", columns=["time", "open", "close", "spread_pips"]).set_index("time")
    if not bars.index.is_monotonic_increasing or not bars.index.is_unique or bars.index.tz is None:
        raise ValueError("Invalid M15 times")
    times = pd.DatetimeIndex(data.timestamp)
    period = timedelta(minutes=15)
    entries = bars.open.reindex(times).to_numpy()
    prior_closes = bars.close.reindex(times - period).to_numpy()
    numeric = data[["m15_return_1", "m15_return_2", "spread_pips", "m15_atr14", "gross_r"]].to_numpy()
    if (not np.isfinite(numeric).all() or not np.isfinite(entries).all() or not np.isfinite(prior_closes).all()
            or np.min(entries) <= 0 or np.min(prior_closes) <= 0 or data.spread_pips.min() <= 0):
        raise ValueError(f"Missing entry inputs: {symbol}")
    tp, sl = (meta["label_parameters"][key] for key in ("tp_mult", "sl_mult"))
    distance = data.m15_atr14.to_numpy() * sl
    if distance.min() <= 0 or set(data.side) - {"BUY", "SELL"}:
        raise ValueError(f"Invalid ATR/direction: {symbol}")
    sign = np.where(data.side == "BUY", 1, -1)
    # Existing physical labels measure bid-reference return. Replace their
    # historical cost scenario once; charge spread on this basis only once.
    exits = entries + sign * data.gross_r.to_numpy() * distance
    slippage, rate = cost_assumptions(symbol)
    fixed_price = (data.spread_pips + slippage) * get_instrument(symbol).pip_size
    data["cost_r"] = (fixed_price + (entries + exits) * rate) / distance
    data["net_r"] = data.gross_r - data.cost_r
    records = data[["m15_atr14", "m15_return_1", "m15_return_2", "spread_pips"]].to_dict("records")
    valid, reclaim = [], []
    for side_name, values, mark in zip(data.side, records, prior_closes, strict=True):
        side = Decision(side_name)
        valid.append(pullback_cost_r(symbol, side, values, mark, tp, sl) < tp / sl)
        reclaim.append(confirmed_pullback(side, values))
    data["cost_ok"] = valid
    data["pullback"] = reclaim
    return data, calibration.timestamp.min(), test.timestamp.min(), bars.index.max() + period, meta, bars.spread_pips


def select(rows, start, end, rule):
    eligible = rows[(rows.timestamp >= start) & (rows.timestamp < end) & (rows.label_end <= end) & rows.cost_ok]
    if rule:
        eligible = eligible.loc[eligible.pullback]
    # No tie-break uses label, exit, ranking fit on outcomes or future price.
    eligible = eligible.sort_values(["timestamp", "symbol"])
    daily, weekly = Counter(), Counter()
    selected = []
    available = None
    last_loss = None
    streak, closing_day_streak = 0, 0
    last_exit_day = None
    for row in eligible.itertuples():
        now = row.timestamp
        if available is not None and now < available:
            continue
        day = now.tz_convert(TZ).date()
        week = day - timedelta(days=day.weekday())
        if daily[day] >= 2 or weekly[week] >= 6:
            continue
        if (day == last_exit_day and closing_day_streak >= 2
                or streak >= 4 and now < last_loss + timedelta(hours=48)):
            continue
        daily[day] += 1
        weekly[week] += 1
        selected.append(row)
        available = max(row.exit_time, now + timedelta(hours=1))
        # Subsequent candidates consult realized results only after this exit.
        exit_day = row.exit_time.tz_convert(TZ).date()
        if exit_day != last_exit_day:
            closing_day_streak = 0
        last_exit_day = exit_day
        if row.net_r < 0:
            last_loss = row.exit_time
            streak += 1
            closing_day_streak += 1
        else:
            streak, closing_day_streak = 0, 0
    return selected, len(eligible)


def metrics(rows, start, end, rule):
    if end <= start:
        raise ValueError("Empty replay interval")
    selected, eligible = select(rows, start, end, rule)
    entries = [r.timestamp for r in selected]
    net = np.array([r.net_r for r in selected], dtype=float)
    cost = np.array([r.cost_r for r in selected], dtype=float)
    # exit_time is the close of the M15 bar that resolves the barrier, not a tick timestamp.
    target_minutes = [(r.exit_time - r.timestamp).total_seconds() / 60
                      for r in selected if r.label == "WIN" and r.net_r > 0]
    first_bar = sum(t <= 15 for t in target_minutes)
    first_two_bars = sum(t <= 30 for t in target_minutes)
    weekdays = [ts.tz_convert(TZ).date() for ts in entries]
    active_weeks = {day - timedelta(days=day.weekday()) for day in weekdays}
    local_start, local_end = start.tz_convert(TZ), end.tz_convert(TZ)
    mondays = pd.date_range(local_start.normalize() - pd.DateOffset(weeks=1),
                            local_end.normalize() + pd.DateOffset(weeks=1), freq="W-MON")
    whole = {a.date() for a, b in zip(mondays[:-1], mondays[1:], strict=True) if a >= local_start and b <= local_end}
    edges = [start, *entries, end]
    gap_days = max((b - a).total_seconds() / 86400 for a, b in zip(edges[:-1], edges[1:], strict=True))
    weeks = (end - start).total_seconds() / (7 * 86400)
    return {
        "start_utc": start.isoformat(), "end_utc": end.isoformat(), "elapsed_weeks": round(weeks, 3),
        "qualified_signals": eligible, "selected_trades": len(net), "trades_per_week": round(len(net) / weeks, 3),
        "full_weeks": len(whole), "zero_weeks": len(whole - active_weeks), "longest_gap_days": round(gap_days, 3),
        "net_win_rate": round(float((net > 0).mean()), 5) if len(net) else None,
        "tp_within_15m_count": first_bar, "tp_within_30m_count": first_two_bars,
        "tp_within_15m_rate": round(first_bar / len(net), 5) if len(net) else None,
        "tp_within_30m_rate": round(first_two_bars / len(net), 5) if len(net) else None,
        "median_profitable_tp_bar_close_minutes": float(np.median(target_minutes)) if target_minutes else None,
        "mean_net_r": round(float(net.mean()), 5) if len(net) else None,
        "stress_2_mean_net_r": round(float((net - cost).mean()), 5) if len(net) else None,
        "by_symbol": dict(Counter(row.symbol for row in selected)),
    }


def report_for(root, *, data_dir=None, models_dir=None, status_path=None):
    data_dir = data_dir or root / "data" / "processed"
    models_dir = models_dir or root / "models"
    status_path = status_path or root / "reports" / "auto_train" / "status.json"
    status = json.loads(status_path.read_text())
    if not status.get("completed_at_utc"):
        raise ValueError("Training cycle is incomplete; retry after completion")
    frames, starts, ends = [], [], []
    spreads = {}
    output = {"strategy": "m15-pullback-reclaim-v1", "cycle_utc": status["completed_at_utc"], "symbols": {}}
    for symbol in SYMBOLS:
        frame, cal_start, test_start, end, meta, spreads[symbol] = load_symbol(
            data_dir, models_dir, symbol, status["symbols"][symbol])
        if end <= test_start:
            raise ValueError(f"No holdout coverage for {symbol}")
        bounds = [cal_start + (test_start - cal_start) * i / 3 for i in range(4)]
        bounds[-1] = test_start
        forward_blocks = [metrics(frame, a, b, True) for a, b in zip(bounds[:-1], bounds[1:], strict=True)]
        output["symbols"][symbol] = {
            "model_id": meta["model_id"],
            "ml_holdout_selected": meta["metrics"]["selected_strategy"]["selected_trades"],
            "calibration_forward_blocks": forward_blocks, "holdout_pullback": metrics(frame, test_start, end, True),
            "holdout_baseline": metrics(frame, test_start, end, False),
        }
        frames.append(frame)
        starts.append(test_start)
        ends.append(end)
    start, end = max(starts), min(ends)
    output["dashboard"] = None
    if start < end:
        common = pd.concat(frames, ignore_index=True)
        for symbol, history in spreads.items():
            # Native bars are keyed by open time. Use the completed bar at decision time.
            bar_close = history.index + timedelta(minutes=15)
            observed = history[(bar_close >= start) & (bar_close < end)]
            usable = observed.gt(0) & observed.le(get_instrument(symbol).max_spread_pips)
            output["symbols"][symbol]["common_window_spreads"] = {
                "native_m15_bars": len(observed), "positive_within_cap": int(usable.sum()),
                "zero_or_missing": int((observed.isna() | observed.le(0)).sum()),
                "above_cap": int(observed.gt(get_instrument(symbol).max_spread_pips).sum()),
                "positive_within_cap_fraction": round(float(usable.mean()), 5) if len(usable) else None,
            }
        score = metrics(common, start, end, True)
        score["comparison"] = {"baseline": metrics(common, start, end, False)}
        output["dashboard"] = score
    else:
        output["portfolio_status"] = "NO_COMMON_HOLDOUT"
    output["assumptions"] = {
        "scope": "Predeclared fixed trigger; earlier chronological blocks are descriptive. No fit or tuning.",
        "interval": "Common holdout through last native close; only complete label horizons.",
        "execution": "Bid-reference next open, stop first on ambiguous bars, calendar includes gaps.",
        "guards": "One position, 60 min apart, 2/day, 6/week (Prague), 2 daily / 4 global losses with 48h cooldown.",
        "ties": "Alphabetical symbol when timestamps match. Each independent block starts flat.",
        "cost_profiles": {s: {"roundtrip_slippage_pips": cost_assumptions(s)[0],
                              "commission_rate_per_side": cost_assumptions(s)[1]} for s in SYMBOLS},
        "costs": "Native spread once and slippage; BTC/XAU notional reserves, FX commission assumed zero.",
        "excluded": ["intrabar bid/ask execution", "historical news, swaps and broker maintenance",
                     "broker minimum stop distance and price rounding", "FTMO equity/funding limits",
                     "bars without a complete return horizon"],
        "stress": "Double all assumed costs on the same selected trades.",
    }
    return output


def write_report(report, output):
    text = json.dumps(report, indent=2, allow_nan=False)
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=output.parent, delete=False) as handle:
        temp = Path(handle.name)
        handle.write(text + "\n")
    try:
        os.chmod(temp, 0o644)
        os.replace(temp, output)
    finally:
        temp.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=PROJECT)
    parser.add_argument("--data-dir", type=Path)
    parser.add_argument("--models-root", type=Path)
    parser.add_argument("--status-path", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    report = report_for(args.root, data_dir=args.data_dir, models_dir=args.models_root, status_path=args.status_path)
    if args.output:
        write_report(report, args.output)
        print(json.dumps(report["dashboard"], allow_nan=False))
    else:
        print(json.dumps(report, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
