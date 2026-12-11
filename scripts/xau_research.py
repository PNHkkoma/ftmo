"""Build XAUUSD samples and run chronological, cost-matched paper comparisons."""

import argparse
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.linear_model import Ridge
from sklearn.preprocessing import StandardScaler

PROJECT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(PROJECT), str(PROJECT / "backend")]

from app.ml.dataset import dataset_hash, validate_bars  # noqa: E402
from app.ml.features import TIMEFRAME_DURATION  # noqa: E402
from scripts.xau_news_context import (  # noqa: E402
    SCHEDULE_FEATURES,
    SURPRISE_FEATURES,
    load_schedule,
    load_surprises,
    news_context,
    utc,
)
from scripts.xau_price_context import (  # noqa: E402
    INSTRUMENT,
    M15,
    MARKET_FEATURES,
    PRICE_FEATURES,
    STRUCTURE_FEATURES,
    entry_session,
    feature_rows,
    spread_acceptable,
)
from scripts.xau_research_execution import (  # noqa: E402
    COMMISSION_RATE,
    DEFAULT_CASH_RISK,
    HOLD,
    HOLD_BARS,
    SL_ATR,
    SLIPPAGE_PRICE,
    TP_ATR,
    position_plan,
    simulate_bar_exit,
)

TRAIN_COLUMNS = ("net_buy_r", "net_sell_r")
DEFAULT_SCHEDULE = PROJECT / "data" / "research" / "us_macro_schedule_2026.json"
RIDGE_ALPHA = 75.0


def variants(include_surprises: bool) -> dict[str, tuple[str, ...]]:
    chart = PRICE_FEATURES + STRUCTURE_FEATURES
    models = {
        "price_legacy_samples": PRICE_FEATURES,
        "price_all_samples": PRICE_FEATURES,
        "chart_structure": chart,
        "news_schedule_market": MARKET_FEATURES + SCHEDULE_FEATURES,
        "hybrid": chart + MARKET_FEATURES + SCHEDULE_FEATURES,
    }
    if include_surprises:
        models["hybrid_news_surprise"] = models["hybrid"] + SURPRISE_FEATURES
    return models


def build_samples(
    frames: dict[str, pd.DataFrame], context: pd.DataFrame, start: pd.Timestamp, end: pd.Timestamp, cash_risk: float
) -> tuple[pd.DataFrame, dict, dict]:
    m15 = frames["M15"]
    times = pd.DatetimeIndex(m15.time)
    closes = times + M15
    opportunities = closes[(closes >= start) & (closes <= end - HOLD)]
    features = feature_rows(frames, opportunities)
    if features.empty:
        raise ValueError("Insufficient closed MT5 history for decisions")
    complete_features = int(len(features))
    features = features.loc[entry_session(features.index)]
    before_spread = int(len(features))
    features = features.loc[spread_acceptable(features.spread_pips, features.spread_atr_ratio)].join(context)
    spreads = m15.spread_pips.to_numpy(dtype=float) * INSTRUMENT.pip_size
    maximum_spread = INSTRUMENT.max_spread_pips * INSTRUMENT.pip_size
    exit_spreads = np.where(np.isfinite(spreads) & (spreads > 0), spreads, maximum_spread)
    prices = m15[["open", "high", "low"]].to_numpy(dtype=float)
    start_indices = times.searchsorted(features.index)
    ledger = {}
    outcomes = []
    rejected = Counter()
    for i, row in zip(start_indices, features.itertuples(), strict=True):
        at = row.Index
        end_index = i + HOLD_BARS
        if end_index >= len(times) or times[i] != at or times[end_index] != at + HOLD:
            rejected["missing_next_open_or_full_horizon"] += 1
            continue
        bid = prices[i, 0]
        ask = bid + row.spread_pips * INSTRUMENT.pip_size
        plans = [position_plan(bid, ask, sign, row.m15_atr14, cash_risk) for sign in (1, -1)]
        if any(plan is None for plan in plans):
            rejected["untradable_two_sided_cost_or_minimum_lot"] += 1
            continue
        buy, sell = (
            simulate_bar_exit(times, prices, exit_spreads, i, plan) for plan in plans
        )
        ledger[at] = {1: buy, -1: sell}
        outcomes.append(
            {"at": at, "label_end": at + HOLD, TRAIN_COLUMNS[0]: buy["net_r"], TRAIN_COLUMNS[1]: sell["net_r"]}
        )
    if not outcomes:
        raise ValueError("No valid outcomes on both sides")
    samples = features.join(pd.DataFrame(outcomes).set_index("at"), how="inner")
    audit = {
        "candidate_m15_closes": int(len(opportunities)),
        "closed_history_complete": complete_features,
        "in_session": before_spread,
        "spread_admissible": int(len(features)),
        "labeled_two_sides": int(len(samples)),
        "legacy_filter_labeled": int(samples.legacy_candidate_side.ne(0).sum()),
        "pullback_labeled": int(samples.pullback_side.ne(0).sum()),
        "first_labeled": samples.index[0],
        "last_labeled": samples.index[-1],
        "label_exclusions": dict(rejected),
    }
    return samples, ledger, audit


def fit_models(training: pd.DataFrame, specs: dict[str, tuple[str, ...]]) -> dict:
    models = {}
    for name, columns in specs.items():
        rows = training.loc[training.legacy_candidate_side != 0] if name == "price_legacy_samples" else training
        if len(rows) <= len(columns):
            raise ValueError(f"Not enough prior labeled rows to fit {name}")
        scaler = StandardScaler()
        normalized = scaler.fit_transform(rows[list(columns)])
        fit = Ridge(alpha=RIDGE_ALPHA).fit(normalized, rows[list(TRAIN_COLUMNS)])
        models[name] = {
            "features": list(columns),
            "mean": scaler.mean_.tolist(),
            "scale": scaler.scale_.tolist(),
            "weights": fit.coef_.tolist(),
            "intercept": fit.intercept_.tolist(),
            "training_rows": int(len(rows)),
        }
    return models


def model_scores(model: dict, frame: pd.DataFrame) -> np.ndarray:
    matrix = frame[model["features"]].to_numpy(dtype=float)
    normalized = (matrix - np.asarray(model["mean"])) / np.asarray(model["scale"])
    scores = normalized @ np.asarray(model["weights"]).T + np.asarray(model["intercept"])
    if scores.shape != (len(frame), 2) or not np.isfinite(scores).all():
        raise ValueError("Invalid research model scores")
    return scores


def decision_sides(scores: np.ndarray) -> np.ndarray:
    buy, sell = scores[:, 0], scores[:, 1]
    return np.where((buy > 0) & (buy > sell), 1, np.where((sell > 0) & (sell > buy), -1, 0))


def chronological_scores(samples: pd.DataFrame, specs: dict, start: pd.Timestamp) -> tuple[dict, list]:
    subsequent_months = pd.date_range(start.normalize() + pd.offsets.MonthBegin(), samples.index[-1], freq="MS")
    folds = [start, *subsequent_months]
    directions = defaultdict(list)
    report = []
    for i, fold in enumerate(folds):
        end = folds[i + 1] if i + 1 < len(folds) else samples.index[-1] + M15
        latest_train = samples.loc[(samples.index < fold) & (samples.label_end < fold)]
        test = samples.loc[(samples.index >= fold) & (samples.index < end)]
        if test.empty:
            continue
        models = fit_models(latest_train, specs)
        report.append(
            {
                "test_from_utc": fold,
                "test_until_exclusive_utc": end,
                "test_decisions": len(test),
                "last_training_label_utc": latest_train.label_end.max(),
                "training_rows_by_model": {name: model["training_rows"] for name, model in models.items()},
            }
        )
        base = test.pullback_side
        guard = ~test.calendar_block
        directions["pullback_reference"].append(base)
        directions["pullback_news_guard"].append(base.where(guard, 0))
        for name, model in models.items():
            side = pd.Series(decision_sides(model_scores(model, test)), index=test.index)
            directions[name].append(side)
            if name == "hybrid":
                directions["hybrid_news_guard"].append(side.where(guard, 0))
    if not report:
        raise ValueError("No out-of-sample folds")
    return {name: pd.concat(values) for name, values in directions.items()}, report


def paper_ledger(directions: pd.Series, outcomes: dict) -> list[dict]:
    trades = []
    next_allowed = pd.Timestamp.min.tz_localize("UTC")
    for at, side in directions[directions != 0].items():
        if at < next_allowed:
            continue
        trade = {"at": at, **outcomes[at][side]}
        trades.append(trade)
        next_allowed = max(at + HOLD, trade["exit_at"])
    return trades


def metrics(trades: list[dict]) -> dict:
    net = np.asarray([trade["net_usd"] for trade in trades])
    realized = np.r_[0.0, net.cumsum()]
    loss = net[net < 0].sum()
    profit = net[net > 0].sum()
    size = len(net)
    return {
        "trades": size,
        "wins": int((net > 0).sum()),
        "losses": int((net < 0).sum()),
        "net_usd": round(float(net.sum()), 4),
        "net_per_trade_usd": round(float(net.mean()), 4) if size else None,
        "profit_factor": round(float(profit / -loss), 4) if loss else None,
        "closed_drawdown_usd": round(float((np.maximum.accumulate(realized) - realized).max()), 4),
        "double_cost_net_usd": round(float(net.sum() - sum(t["incremental_cost_stress_usd"] for t in trades)), 4),
        "worst_trade_usd": round(float(net.min()), 4) if size else None,
        "losses_beyond_planned_risk": int(sum(t["net_usd"] < -t["planned_loss_usd"] - 0.01 for t in trades)),
        "exit_reasons": dict(Counter(t["reason"] for t in trades)),
    }


def weekly_interval(trades: list[dict]) -> list[float] | None:
    weeks = defaultdict(list)
    for trade in trades:
        iso = trade["at"].isocalendar()
        weeks[(iso.year, iso.week)].append(trade["net_usd"])
    if len(weeks) < 2:
        return None
    totals = np.array([sum(values) for values in weeks.values()])
    counts = np.array([len(values) for values in weeks.values()])
    picks = np.random.default_rng(6502).integers(0, len(weeks), (2500, len(weeks)))
    means = totals[picks].sum(axis=1) / counts[picks].sum(axis=1)
    return np.percentile(means, [2.5, 97.5]).round(4).tolist()


def read_history(snapshot: Path, start: pd.Timestamp, end: pd.Timestamp) -> tuple[dict, dict]:
    frames, provenance = {}, {}
    for name, step in TIMEFRAME_DURATION.items():
        path = snapshot / f"{name}.parquet"
        data = pd.read_parquet(path)
        times = pd.DatetimeIndex(data.time)
        if times.tz is None:
            raise ValueError(f"Timezone required for {name}")
        data["time"] = times.tz_convert("UTC")
        frame = validate_bars(data.loc[(data.time >= start) & (data.time + step <= end)].reset_index(drop=True))
        if name == "M15" and not frame.time.dt.floor("15min").eq(frame.time).all():
            raise ValueError("M15 history is off the decision grid")
        frames[name] = frame
        provenance[name] = {
            "source_sha256": dataset_hash(path), "used_rows": len(frame),
            "first_open_utc": frame.time.iloc[0], "last_open_utc": frame.time.iloc[-1],
        }
    return frames, provenance


def save_json(path: Path, output: dict) -> None:
    temporary = path.with_suffix(path.suffix + ".part")
    temporary.write_text(json.dumps(output, default=str, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    temporary.replace(path)


def replay(args):
    start, test_start, end = map(utc, (args.start, args.test_start, args.end))
    if not start < test_start < end <= start + pd.DateOffset(years=1):
        raise ValueError("Use at most one year, with chronological train/test bounds")
    if not np.isfinite(args.cash_risk) or args.cash_risk <= 0:
        raise ValueError("Cash risk must be finite and positive")
    frames, provenance = read_history(args.snapshot, start, end)
    events, sources = load_schedule(args.schedule, start, end)
    surprises = [s for s in load_surprises(args.news_observations) if start <= s.available_at < end]
    context = news_context(pd.DatetimeIndex(frames["M15"].time) + M15, events, surprises)
    samples, outcomes, sampling = build_samples(frames, context, start, end, args.cash_risk)
    specs = variants(bool(surprises))
    directions, folds = chronological_scores(samples, specs, test_start)
    results = {}
    for name, signals in directions.items():
        trades = paper_ledger(signals, outcomes)
        monthly = {
            fold["test_from_utc"].strftime("%Y-%m"): metrics(
                [t for t in trades if fold["test_from_utc"] <= t["at"] < fold["test_until_exclusive_utc"]]
            )
            for fold in folds
        }
        results[name] = {
            **metrics(trades),
            "weekly_bootstrap_95_mean_usd": weekly_interval(trades),
            "decisions_buy": int(signals.eq(1).sum()),
            "decisions_sell": int(signals.eq(-1).sum()),
            "decisions_skip": int(signals.eq(0).sum()),
            "monthly": monthly,
            "ledger": trades,
        }
    args.output.mkdir(exist_ok=True, parents=True)
    snapshot_name = args.snapshot_id or args.snapshot.name
    report = {
        "mode": "historical_mt5_demo_paper_replay",
        "symbol": "XAUUSD",
        "snapshot": snapshot_name,
        "data_from_utc": start,
        "data_until_utc": end,
        "test_start_utc": test_start,
        "provenance": provenance,
        "assumptions": {
            "risk_usd": args.cash_risk, "sl_atr": SL_ATR, "tp_atr": TP_ATR,
            "max_hold_minutes": int(HOLD / pd.Timedelta(minutes=1)), "min_entry_interval_minutes": 60,
            "notional_commission_rate_each_side": COMMISSION_RATE, "round_trip_slippage_price": SLIPPAGE_PRICE,
            "fills": "M15 bid OHLC, prior closed spread at next open, ask reconstructed, stop-first ambiguity",
            "cost_stress": "Charge a second estimated spread, commission and slippage on the same simulated fills",
            "guard": "Skip entries from 60 minutes before through 15 minutes after scheduled CPI, NFP and FOMC",
            "scoring": "Estimate net risk multiples for BUY and SELL; SKIP when neither expected value is positive",
            "ridge_alpha": RIDGE_ALPHA,
            "evaluation": "expanding monthly folds; same snapshot overlaps previous exploratory research",
        },
        "calendar": {
            "source_urls": sources, "release_slots_in_window": sum(start <= event.at <= end for event in events),
            "verified_numeric_surprises_in_window": len(surprises), "scheduled_data_only": not bool(surprises),
        },
        "sampling": sampling,
        "folds": folds,
        "results": results,
    }
    save_json(args.output / "replay.json", report)
    final_training = samples.loc[samples.label_end < end]
    save_json(
        args.output / "shadow_models.json",
        {
            "schema_version": 1,
            "snapshot": snapshot_name,
            "training_cutoff_utc": end,
            "label_end_utc": final_training.label_end.max(),
            "risk_usd": args.cash_risk,
            "models": fit_models(final_training, specs),
        },
    )
    print(json.dumps({
        "sampling": sampling,
        "calendar": report["calendar"],
        "results": {name: {k: v for k, v in summary.items() if k not in {"ledger", "monthly"}}
                    for name, summary in results.items()},
    }, default=str, indent=2, allow_nan=False))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--snapshot", type=Path, required=True)
    parser.add_argument("--snapshot-id")
    parser.add_argument("--start", default="2025-11-26T00:00:00Z")
    parser.add_argument("--test-start", default="2026-04-01T00:00:00Z")
    parser.add_argument("--end", default="2026-11-25T23:15:00Z")
    parser.add_argument("--schedule", type=Path, default=DEFAULT_SCHEDULE)
    parser.add_argument("--news-observations", type=Path)
    parser.add_argument("--cash-risk", type=float, default=DEFAULT_CASH_RISK)
    parser.add_argument("--output", type=Path, required=True)
    replay(parser.parse_args())


if __name__ == "__main__":
    main()
