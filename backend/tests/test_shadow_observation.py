from datetime import datetime, timedelta, timezone
from uuid import uuid4

import pytest

from app.db.models import Signal, TelemetrySample
from app.db.session import SessionLocal
from app.services.shadow_observation import shadow_observations

START = datetime(2026, 1, 6, 9, tzinfo=timezone.utc)


def plan(side="BUY", **overrides):
    buy = side == "BUY"
    return {
        "strategy": "pullback-shadow-v1", "decision": side, "as_of": START.isoformat(),
        "expires_at": (START + timedelta(minutes=3)).isoformat(), "entry_bid": 100,
        "entry_ask": 101, "entry_price": 101 if buy else 100, "stop_price": 99 if buy else 102,
        "target_price": 105 if buy else 96, "commission_price": .10, "slippage_price": .30,
        "commission_rate_per_side": .001, **overrides,
    }


def signal(db, identity, data, mode="SHADOW", *, symbol="EURUSD", timestamp=START, signal_id=None):
    db.add(Signal(id=signal_id or str(uuid4()), idempotency_key=str(uuid4()), account_hash=identity,
                  timestamp=timestamp, symbol=symbol,
                  candidate_direction="SKIP", local_features={}, ai_decision="SKIP", risk_decision="SKIP",
                  final_decision="SKIP", reason_codes=[], response={"shadow_rule": data}, execution_mode=mode))


def sample(db, identity, seconds, bid, ask, *, quote_seconds=None, connected=True, session=True, symbol="EURUSD"):
    timestamp = START + timedelta(seconds=seconds)
    tick = timestamp if quote_seconds is None else START + timedelta(seconds=quote_seconds)
    quote = {"symbol": symbol, "timestamp_utc": tick.isoformat(), "bid": bid, "ask": ask, "session_open": session}
    payload = {"terminal_connected": connected, "is_demo": True, "observation": {"quotes": [quote]}}
    db.add(TelemetrySample(account_hash=identity, timestamp=timestamp, payload=payload))


def report(db, identity, seconds):
    db.flush()
    return shadow_observations(db, identity, START + timedelta(seconds=seconds), None)


def test_target_uses_liquidation_quote_caps_gap_and_accounts_for_spread_once():
    with SessionLocal() as db:
        signal(db, "A", plan())
        signal(db, "B", plan())
        signal(db, "A", plan(), mode="DEMO_AUTO")
        signal(db, "A", plan(strategy="another-strategy"))
        sample(db, "B", 10, 95, 96)
        sample(db, "A", 10, 94, 95, symbol="USDJPY")
        sample(db, "A", 20, 90, 91, quote_seconds=-5)
        sample(db, "A", 30, 104, 106)  # Ask crosses TP but BUY exits on bid.
        sample(db, "A", 31, 90, 91, quote_seconds=30)  # Duplicate quote timestamp.
        sample(db, "A", 60, 107, 108)
        first = report(db, "A", 60)
        assert first == report(db, "A", 60)
        assert first["counts"] == dict(setups=1, pending=0, target=1, stop=0, timeout=0, incomplete=0)
        trade, = first["recent"]
        assert trade["exit_price"] == 105
        assert trade["observed_r"] == 2
        assert trade["estimated_net_r"] == pytest.approx(2 - (.4 + .001 * 206) / 2)
        assert report(db, None, 60)["recent"] == []


def test_short_exit_on_ask_retains_adverse_gap_and_ignores_future_samples():
    with SessionLocal() as db:
        signal(db, "B", plan("SELL"))
        sample(db, "B", 40, 95, 97)
        sample(db, "B", 70, 103, 104)
        assert report(db, "B", 50)["counts"]["pending"] == 1
        trade, = report(db, "B", 90)["recent"]
        assert trade["status"] == "STOP"
        assert trade["exit_price"] == 104
        assert trade["observed_r"] == -2


def test_gaps_and_stale_disconnected_or_closed_market_quotes_leave_outcome_unknown():
    with SessionLocal() as db:
        signal(db, "C", plan())
        sample(db, "C", 30, 107, 108, connected=False)
        sample(db, "C", 60, 107, 108, session=False)
        sample(db, "C", 100, 107, 108, quote_seconds=150)
        sample(db, "C", 200, 107, 108, quote_seconds=5)
        sample(db, "C", 210, 107, 108)
        trade, = report(db, "C", 230)["recent"]
        assert trade["status"] == "INCOMPLETE"
        assert trade["reason"] == "QUOTE_GAP" and trade["estimated_net_r"] is None


def test_timeout_uses_first_liquidation_quote_after_expiry_and_flags_unknown_costs():
    with SessionLocal() as db:
        signal(db, "D", plan(commission_price=None))
        sample(db, "D", 60, 100, 101)
        sample(db, "D", 119, 100, 101)
        sample(db, "D", 179, 102, 103)
        sample(db, "D", 182, 106, 107)
        trade, = report(db, "D", 220)["recent"]
        assert trade["status"] == "TIMEOUT" and trade["exit_price"] == 105 and trade["sampled_exit_quote"] == 106
        assert trade["observed_r"] == 2 and trade["estimated_net_r"] is None
        assert report(db, "D", 24 * 3600 + 1)["counts"]["setups"] == 0


def test_invalid_frozen_plan_is_reported_as_incomplete():
    with SessionLocal() as db:
        signal(db, "E", plan(stop_price=106))
        trade, = report(db, "E", 30)["recent"]
        assert trade["status"] == "INCOMPLETE" and trade["reason"] == "INVALID_PLAN"

@pytest.mark.parametrize("bar", [START.isoformat(), "invalid"])
def test_one_observation_per_symbol_and_bar_with_deterministic_first_quote(bar):
    def at(seconds):
        return (START + timedelta(seconds=seconds)).isoformat()

    with SessionLocal() as db:
        # Insert the later observation first; equal observation times break ties by snapshot stamp, then ID.
        signal(db, "F", plan("SELL", bar_closed_at=bar, as_of=at(15)), signal_id="F1")
        signal(db, "F", plan("SELL", bar_closed_at=bar, as_of=at(10)), signal_id="F3")
        signal(db, "F", plan(bar_closed_at=bar, as_of=at(10)), signal_id="F2")
        signal(db, "F", plan("SELL", bar_closed_at=bar, as_of=at(11)), symbol="USDJPY")
        sample(db, "F", 60, 106, 107)
        sample(db, "F", 60, 94, 95, symbol="USDJPY")
        result = report(db, "F", 80)
        assert result["counts"]["setups"] == result["counts"]["target"] == 2
        assert [(r["symbol"], r["side"], r["signal_at"]) for r in result["recent"]] == [
            ("USDJPY", "SELL", at(11)), ("EURUSD", "BUY", at(10)),
        ]


def test_retry_inside_rolling_window_does_not_revive_earlier_observation():
    with SessionLocal() as db:
        signal(db, "G", plan(bar_closed_at=START.isoformat()))
        later = START + timedelta(seconds=45)
        signal(db, "G", plan(bar_closed_at=START.isoformat(), as_of=later.isoformat()), timestamp=later)
        assert report(db, "G", 24 * 3600 + 30)["counts"]["setups"] == 0
