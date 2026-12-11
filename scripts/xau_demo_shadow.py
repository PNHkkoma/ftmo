"""Evaluate frozen XAUUSD models against sampled quotes from a demo-only feed."""

import argparse
import json
import sys
from dataclasses import asdict
from pathlib import Path

import numpy as np
import pandas as pd

PROJECT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(PROJECT), str(PROJECT / "backend")]

from scripts.xau_news_context import load_schedule, load_surprises, news_context, utc  # noqa: E402
from scripts.xau_price_context import INSTRUMENT, M15, entry_session, feature_rows, spread_acceptable  # noqa: E402
from scripts.xau_research import DEFAULT_SCHEDULE, decision_sides, metrics, model_scores, save_json  # noqa: E402
from scripts.xau_research_execution import HOLD, Plan, close_position, position_plan  # noqa: E402

ENTRY_WINDOW = pd.Timedelta(seconds=90)
MAX_QUOTE_GAP = pd.Timedelta(minutes=3)


def checked_quotes(feed: dict) -> pd.DataFrame:
    quotes = pd.DataFrame(feed.get("quotes", []))
    if quotes.empty:
        return quotes
    for column in ("sample_at", "tick_at"):
        quotes[column] = [utc(value) for value in quotes[column]]
    quote_age = quotes.sample_at - quotes.tick_at
    valid = (
        quote_age.between(pd.Timedelta(seconds=0), ENTRY_WINDOW)
        & np.isfinite(quotes.bid) & np.isfinite(quotes.ask) & (quotes.bid > 0) & (quotes.ask > quotes.bid)
    )
    return quotes.loc[valid].sort_values(["sample_at", "tick_at"]).drop_duplicates("tick_at", keep="first")


def get_frames(feed: dict) -> dict:
    frames = {}
    for timeframe, rows in feed.get("bars", {}).items():
        frame = pd.DataFrame(rows)
        if frame.empty:
            return {}
        for column in ("time", "ingested_at"):
            frame[column] = [utc(value) for value in frame[column]]
        frames[timeframe] = frame
    return frames


def evaluate_decision(
    at: pd.Timestamp,
    quotes: pd.DataFrame,
    bars: dict,
    context: pd.DataFrame,
    models: dict,
    cash_risk: float,
    *,
    current_calendar: dict | None = None,
) -> dict:
    if quotes.empty:
        return {"at": at, "status": "NO_DEMO_QUOTES"}
    candidates = quotes.loc[(quotes.tick_at >= at) & (quotes.sample_at.between(at, at + ENTRY_WINDOW))]
    if candidates.empty:
        return {"at": at, "status": "NO_QUOTE_IN_ENTRY_WINDOW"}
    if not entry_session(pd.DatetimeIndex([at]))[0]:
        return {"at": at, "status": "SESSION_FILTER"}
    # Each quote is considered in observation order; an unreceived bar cannot score yet.
    row = None
    for quote in candidates.itertuples():
        if not quote.session_open or not quote.session_close_at:
            return {"at": at, "status": "SESSION_FILTER"}
        if utc(quote.session_close_at) - quote.sample_at <= pd.Timedelta(hours=2):
            return {"at": at, "status": "BROKER_NEAR_CLOSE"}
        if current_calendar is not None and not current_calendar["live_calendar_allowed"]:
            return {"at": at, "status": current_calendar["live_calendar_status"]}
        known = {tf: frame.loc[frame.ingested_at <= quote.sample_at] for tf, frame in bars.items()}
        spread = (quote.ask - quote.bid) / INSTRUMENT.pip_size
        row = feature_rows(known, pd.DatetimeIndex([at]), live_spreads=np.array([spread]))
        if not row.empty:
            break
    if row is None or row.empty:
        return {"at": at, "status": "INCOMPLETE_CLOSED_HISTORY"}
    tick_info = {
        "at": at, "quote_utc": quote.tick_at, "sample_utc": quote.sample_at, "bid": quote.bid, "ask": quote.ask,
    }
    row = row.join(context)
    atr = float(row.m15_atr14.iloc[0])
    if not bool(spread_acceptable(spread, float(row.spread_atr_ratio.iloc[0]))):
        return {**tick_info, "status": "SPREAD_FILTER", "spread_price": float(quote.ask - quote.bid)}

    blocked = bool(row.calendar_block.iloc[0])
    if current_calendar is not None:
        blocked |= any(
            utc(event["start"]) - HOLD <= quote.sample_at <= utc(event["end"]) + M15
            for event in current_calendar["live_usd_intervals"]
        )
    pullback = int(row.pullback_side.iloc[0])
    decisions = {"pullback_reference": (pullback, None), "pullback_news_guard": (0 if blocked else pullback, None)}
    for name, model in models.items():
        scores = model_scores(model, row)
        side = int(decision_sides(scores)[0])
        decisions[name] = (side, scores[0].tolist())
        if name == "hybrid":
            decisions["hybrid_news_guard"] = (0 if blocked else side, scores[0].tolist())

    decision_result = {}
    for name, (side, scores) in decisions.items():
        plan = position_plan(quote.bid, quote.ask, side, atr, cash_risk) if side else None
        reason = ("PAPER_SIGNAL" if plan else "INSUFFICIENT_LOT_OR_COST") if side else "SKIP"
        if name.endswith("_guard") and blocked:
            reason = "SCHEDULED_NEWS_BLOCK"
        decision_result[name] = {"status": reason, "projected_net_r_buy_sell": scores,
                                 "plan": asdict(plan) if plan else None}
    return {
        **tick_info, "status": "SCORED", "calendar_block": blocked, "atr": atr, "decisions": decision_result,
    }


def sampled_exit(at: pd.Timestamp, quotes: pd.DataFrame, observed: dict, plan) -> tuple[dict | None, str]:
    later = quotes.loc[quotes.sample_at > observed["sample_utc"]]
    end_at = at + HOLD
    previous = observed["sample_utc"]
    for tick in later.itertuples():
        if tick.sample_at - previous > MAX_QUOTE_GAP:
            return None, "QUOTE_GAP"
        previous = tick.sample_at
        quote = tick.bid if plan.side == 1 else tick.ask
        spread = tick.ask - tick.bid
        if tick.tick_at >= end_at:
            return close_position(plan, tick.tick_at, quote, spread, "TIME"), "CLOSED"
        if plan.side * (quote - plan.stop) <= 0:
            return close_position(plan, tick.tick_at, quote, spread, "SL_SAMPLED"), "CLOSED"
        if plan.side * (quote - plan.target) >= 0:
            return close_position(plan, tick.tick_at, plan.target, spread, "TP_SAMPLED"), "CLOSED"
    return None, "AWAIT_EXIT_QUOTE"


def paper_replay(observations: list[dict], quotes: pd.DataFrame, model_names: list[str]) -> dict:
    result = {}
    names = ["pullback_reference", "pullback_news_guard", *model_names, "hybrid_news_guard"]
    for name in names:
        trades, pending = [], []
        next_allowed = None
        for observation in observations:
            plan = observation.get("decisions", {}).get(name, {}).get("plan")
            at = observation["at"]
            if not plan or (next_allowed is not None and at < next_allowed):
                continue
            outcome, status = sampled_exit(at, quotes, observation, Plan(**plan))
            next_allowed = max(at + HOLD, outcome["exit_at"]) if outcome else at + HOLD
            if outcome:
                trades.append({"at": at, "sampled_entry_utc": observation["quote_utc"], **outcome})
            else:
                pending.append({"at": at, "reason": status, "plan": plan})
        result[name] = {**metrics(trades), "unresolved": pending, "ledger": trades}
    return result


def run(args) -> dict:
    model_bundle = json.loads(args.models.read_text(encoding="utf-8-sig"))
    if model_bundle["schema_version"] != 1:
        raise ValueError("Unsupported model bundle")
    cutoff = utc(model_bundle["training_cutoff_utc"])
    if utc(model_bundle["label_end_utc"]) >= cutoff:
        raise ValueError("Model uses labels after its declared cutoff")
    feed = json.loads(args.feed.read_text(encoding="utf-8-sig"))
    captured = utc(feed["captured_at"])
    if feed["connection"] != "CONNECTED_DEMO_SAMPLES":
        return {"mode": "PAPER", "status": feed["connection"], "captured_at": captured}
    start = max(utc(feed["since"]), cutoff).ceil("15min")
    if start > captured:
        return {"mode": "PAPER", "status": "NO_POST_TRAIN_PERIOD", "captured_at": captured}
    events, _ = load_schedule(args.schedule, start, captured)
    shocks = load_surprises(args.news_observations)
    quotes = checked_quotes(feed)
    dates = pd.date_range(start, captured.floor("15min"), freq=M15)
    context = news_context(dates, events, shocks)
    bars = get_frames(feed)
    if not bars:
        return {"mode": "PAPER", "status": "INCOMPLETE_CLOSED_HISTORY", "captured_at": captured}
    models = model_bundle["models"]
    cash_risk = model_bundle["risk_usd"]
    decisions = [evaluate_decision(at, quotes, bars, context, models, cash_risk) for at in dates]
    latest = {
        "at": dates[-1],
        "status": "ENTRY_WINDOW_PASSED",
        "age_seconds_at_capture": (captured - dates[-1]).total_seconds(),
    }
    if captured <= dates[-1] + ENTRY_WINDOW:
        latest = evaluate_decision(dates[-1], quotes, bars, context, models, cash_risk, current_calendar=feed)
    return {
        "mode": "PAPER_SAMPLED_MT5_DEMO_QUOTES",
        "captured_at": captured, "scored_from_utc": start, "training_cutoff_utc": cutoff,
        "input_quote_samples": len(feed["quotes"]), "fresh_unique_tick_samples": len(quotes),
        "live_calendar_status": feed["live_calendar_status"], "actual_orders_submitted": 0,
        "observed_decisions": len(decisions), "scored_decisions": sum(row["status"] == "SCORED" for row in decisions),
        "latest_decision": latest, "decisions": decisions, "results": paper_replay(decisions, quotes, list(models)),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--feed", type=Path, required=True)
    parser.add_argument("--models", type=Path, required=True)
    parser.add_argument("--schedule", type=Path, default=DEFAULT_SCHEDULE)
    parser.add_argument("--news-observations", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    output = run(args)
    save_json(args.output, output)
    print(json.dumps({key: value for key, value in output.items() if key != "decisions"}, default=str, indent=2))
