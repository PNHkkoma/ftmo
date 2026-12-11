from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.api.operations import NoticeInput
from app.config import Settings
from app.db.models import OperatingNotice
from app.db.session import Base
from app.domain.enums import Decision, ExecutionMode
from app.domain.schemas import AccountSnapshot, MarketSnapshot
from app.main import app
from app.risk.engine import evaluate_risk
from app.risk.session_guard import session_allowed, session_context
from app.services.entry_window import entry_window_allowed
from app.services.operating_guard import operating_allowed
from app.strategy.strategy_v2 import decide_v2


def settings(**changes):
    defaults = {"symbols": "EURUSD,BTCUSD", "btc_rule_trial_enabled": True,
                "btc_trial_cost_model_confirmed": True, "allowed_accounts": "demo-btc"}
    return Settings(**(defaults | changes))


def request(**changes):
    now = datetime.now(timezone.utc)
    account = dict(login="demo-btc", is_demo=True, balance=50000, equity=50000, initial_balance=50000,
                   trades_today=50, trades_week=150)
    account.update(changes)
    return SimpleNamespace(account=AccountSnapshot(**account), market=MarketSnapshot(
        symbol="BTCUSD", bid=100000, ask=100010, spread_pips=10, timestamp_utc=now,
        session_open=True, session_close_utc=now + timedelta(hours=10), session_checked_at=now),
        position=None, bars_m15=[], bars_h1=[], bars_h4=[])


def test_btc_risk_ten_dollars_without_day_week_count_cap():
    result = evaluate_risk(request(), settings())
    assert result.allowed and result.risk_pct == .02
    higher = evaluate_risk(request(balance=60000, equity=60000), settings())
    assert higher.allowed and higher.risk_pct * 60000 / 100 <= 10


@pytest.mark.parametrize("age,allowed", [(-1, False), (2, False), (3, True), (59, True), (61, False), (900, False)])
def test_btc_auto_entry_window_before_execution_lease(age, allowed):
    payload = request()
    now = payload.market.timestamp_utc
    payload.bars_m15 = [SimpleNamespace(time=now - timedelta(minutes=15, seconds=age))]
    assert entry_window_allowed(payload, settings(execution_mode=ExecutionMode.DEMO_AUTO), now)[0] == allowed
    assert entry_window_allowed(payload, settings(), now)[0]


def test_btc_auto_requires_closed_bars_for_entry_window():
    payload = request()
    assert not entry_window_allowed(payload, settings(execution_mode=ExecutionMode.DEMO_AUTO),
                                    payload.market.timestamp_utc)[0]


def test_btc_trial_rejects_unconfirmed_execution_cost_model():
    result = evaluate_risk(request(), settings(btc_trial_cost_model_confirmed=False))
    assert not result.allowed and result.reason_codes == ["BTC_TRIAL_COST_MODEL_UNCONFIRMED"]


@pytest.mark.parametrize("change,reason", [({"is_demo": False}, "NON_DEMO_ACCOUNT"),
    ({"positions_count": 1}, "POSITION_ALREADY_OPEN"), ({"pending_orders_count": 1}, "PENDING_ORDER_EXISTS"),
    ({"realized_pnl_today": -300}, "DAILY_RISK_LOCK"), ({"realized_pnl_week": -625}, "WEEKLY_RISK_LOCK"),
    ({"equity": 48500}, "TOTAL_DRAWDOWN_LOCK"), ({"consecutive_losses_day": 2}, "DAILY_LOSS_STREAK_LOCK"),
    ({"last_trade_at": datetime.now(timezone.utc)}, "TRADE_COOLDOWN")])
def test_trial_does_not_bypass_loss_or_position_guards(change, reason):
    result = evaluate_risk(request(**change), settings())
    assert not result.allowed and result.reason_codes == [reason]


def test_other_markets_and_unconfigured_btc_cannot_execute_trial():
    payload = request()
    payload.market.symbol = "EURUSD"
    assert evaluate_risk(payload, settings()).reason_codes == ["RULE_TRIAL_SYMBOL_NOT_ENABLED"]
    regular = Settings(symbols="EURUSD,BTCUSD")
    assert evaluate_risk(request(), regular).reason_codes == ["MAX_TRADES_DAY"]
    with pytest.raises(ValueError):
        settings(btc_rule_trial_risk_pct=.03)
    with pytest.raises(ValueError):
        settings(min_seconds_between_trades=0)


def test_weekend_btc_requires_fresh_verified_broker_session():
    payload = request()
    now = payload.market.timestamp_utc
    assert session_allowed(now, settings(), "BTCUSD", payload.market)[0]
    assert not session_allowed(now, settings(), "BTCUSD")[0]
    payload.market.session_open = False
    assert not session_allowed(now, settings(), "BTCUSD", payload.market)[0]
    payload.market.session_open = True
    payload.market.session_close_utc = now + timedelta(hours=2)
    assert session_allowed(now, settings(), "BTCUSD", payload.market)[1] == "BROKER_CLOSE_BUFFER_2H"
    payload.market.session_close_utc = now + timedelta(hours=5)
    payload.market.session_checked_at = now - timedelta(minutes=3)
    assert session_allowed(now, settings(), "BTCUSD", payload.market)[1] == "BROKER_SESSION_STALE"


@pytest.mark.parametrize(("hour", "minute", "session_open", "close_in", "quote_age", "expected"), [
    (2, 30, True, 10, 0, "BROKER_SESSION_OK"),
    (2, 30, False, 10, 0, "BROKER_SESSION_UNVERIFIED"),
    (2, 30, True, 2, 0, "BROKER_CLOSE_BUFFER_2H"),
    (2, 30, True, 10, 180, "BROKER_SESSION_STALE"),
    (21, 46, True, 10, 0, "ROLLOVER_GUARD"),
])
def test_demo_forex_follows_broker_session(monkeypatch, hour, minute, session_open, close_in, quote_age, expected):
    from app.risk import session_guard
    now = datetime(2026, 11, 24, hour, minute, tzinfo=timezone.utc)
    monkeypatch.setattr(session_guard, "datetime", SimpleNamespace(now=lambda tz: now))
    cfg = Settings(execution_mode="DEMO_AUTO", allowed_accounts="1515383827", ftmo_stage="FREE_TRIAL",
                   ftmo_account_type="STANDARD", risk_per_trade_pct=.01, max_open_risk_pct=.01,
                   demo_pullback_enabled=True)
    market = SimpleNamespace(session_open=session_open, session_checked_at=now - timedelta(seconds=quote_age),
                             session_close_utc=now + timedelta(hours=close_in))
    assert session_allowed(now, cfg, "EURUSD", market) == (expected == "BROKER_SESSION_OK", expected)
    if hour < 6:
        assert session_allowed(now, Settings(), "EURUSD", market) == (False, "OUTSIDE_ENTRY_WINDOW")


def test_session_labels_follow_dst_and_do_not_open_forex_weekends():
    summer = session_context(datetime(2026, 7, 6, 7, tzinfo=timezone.utc))
    winter = session_context(datetime(2026, 1, 5, 7, tzinfo=timezone.utc))
    assert next(s for s in summer if s["name"] == "London")["active"]
    assert not next(s for s in winter if s["name"] == "London")["active"]
    assert not any(s["active"] for s in session_context(datetime(2026, 9, 5, 12, tzinfo=timezone.utc)))
    assert not session_allowed(datetime(2026, 9, 5, 12, tzinfo=timezone.utc), settings())[0]


def test_notices_require_review_and_blocks_always_win():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    now = datetime.now(timezone.utc)
    with Session(engine) as db:
        assert operating_allowed(db, settings(), "BTCUSD")[1] == "OPERATING_NEWS_MAINTENANCE_REVIEW_REQUIRED"
        review = OperatingNotice(symbol="BTCUSD", action="REVIEW", starts_at=now - timedelta(seconds=1),
                                 ends_at=now + timedelta(hours=1), note="Reviewed official updates",
                                 source="FTMO updates", created_at=now)
        db.add(review)
        db.commit()
        assert operating_allowed(db, settings(), "BTCUSD")[0]
        db.add(OperatingNotice(symbol="*", action="BLOCK", starts_at=now, ends_at=now + timedelta(hours=2),
                               note="Scheduled maintenance", source="operator", created_at=now))
        db.commit()
        assert operating_allowed(db, settings(), "BTCUSD")[1] == "OPERATOR_EVENT_BLOCK"
        assert not operating_allowed(db, settings(), "BTCUSD", now + timedelta(hours=3))[0]


def test_manual_inputs_are_structured_aware_and_admin_only():
    now = datetime.now(timezone.utc)
    fields = dict(symbol="BTCUSD", action="REVIEW", starts_at=now, ends_at=now + timedelta(hours=25),
                  note="Reviewed updates", source="FTMO")
    with pytest.raises(ValueError):
        NoticeInput(**fields)
    fields.update(ends_at=now + timedelta(hours=1), starts_at=now.replace(tzinfo=None))
    with pytest.raises(ValueError):
        NoticeInput(**fields)
    with TestClient(app) as client:
        fields.update(starts_at=now.isoformat(), ends_at=(now + timedelta(hours=1)).isoformat())
        assert client.post("/v2/admin/notices", json=fields).status_code == 401
        bot_header = {"X-Admin-Secret": "test-only-secret-that-is-longer-than-32-bytes"}
        assert client.post("/v2/admin/notices", json=fields, headers=bot_header).status_code == 401


@pytest.mark.parametrize("atr", [200, 100])
def test_rule_trial_is_explicit_and_never_invents_model_probability(monkeypatch, atr):
    module = "app.strategy.strategy_v2."
    vector = SimpleNamespace(values={"spread_atr_ratio": .05, "m15_atr14": atr}, schema_version="test")
    monkeypatch.setattr(module + "build_features", lambda *a, **kw: vector)
    monkeypatch.setattr(module + "classify", lambda *a: "TREND")
    monkeypatch.setattr(module + "setup_direction", lambda *a: Decision.BUY)
    monkeypatch.setattr(module + "entry_aligned", lambda *a: True)
    monkeypatch.setattr(module + "news_allowed", lambda *a, **kw: (True, "NEWS_CLEAR"))
    monkeypatch.setattr(module + "score", lambda *a, **kw: pytest.fail("trial must not call ML inference"))
    result = decide_v2(request(), settings(execution_mode=ExecutionMode.DEMO_AUTO))
    if atr == 100:
        assert result.response.reason_codes == ["TRIAL_TARGET_WITHIN_COST_RESERVE"]
        assert not result.response.execute_allowed and result.response.trade_signature is None
        assert result.features["trial_cost_reserve_r"] > 0.60 / 0.45
        return
    assert result.response.execute_allowed
    assert result.response.strategy_version == "btc-rule-trial-v1"
    assert result.response.risk_pct == .02
    assert result.response.model is None and result.response.expected_value_r is None
    assert result.response.trade_signature
    monkeypatch.setattr(module + "news_allowed", lambda *a, **kw: (False, "NEWS_STALE"))
    assert not decide_v2(request(), settings(execution_mode=ExecutionMode.DEMO_AUTO)).response.execute_allowed


def test_xau_trial_is_explicit_ten_dollar_demo_only_and_keeps_frequency_caps():
    xau_settings = Settings(
        symbols="EURUSD,XAUUSD", xau_rule_trial_enabled=True,
        xau_trial_cost_model_confirmed=True, allowed_accounts="demo-btc",
    )
    payload = request(trades_today=0, trades_week=0)
    payload.market.symbol = "XAUUSD"
    payload.market.bid, payload.market.ask, payload.market.spread_pips = 4400.0, 4400.4, 4.0
    result = evaluate_risk(payload, xau_settings)
    assert result.allowed and result.risk_pct == .02
    assert xau_settings.rule_trial_strategy_for("XAUUSD") == "xau-rule-trial-v1"
    assert xau_settings.rule_trial_model_reason_for("XAUUSD") == "XAU_RULE_TRIAL_NO_ML_PROBABILITY"
    frequent = request(trades_today=2, trades_week=2)
    frequent.market.symbol = "XAUUSD"
    frequent.market.bid, frequent.market.ask, frequent.market.spread_pips = 4400.0, 4400.4, 4.0
    assert evaluate_risk(frequent, xau_settings).allowed is False
    payload.market.symbol = "EURUSD"
    assert evaluate_risk(payload, xau_settings).reason_codes == ["RULE_TRIAL_SYMBOL_NOT_ENABLED"]


@pytest.mark.parametrize("symbol,bid,ask,spread", [
    ("EURUSD", 1.0800, 1.0801, 1.0),
    ("USDJPY", 150.00, 150.01, 1.0),
])
def test_fx_trial_allows_both_pairs_with_bounded_cash_risk(symbol, bid, ask, spread):
    fx_settings = Settings(
        symbols="EURUSD,USDJPY", fx_rule_trial_enabled=True,
        fx_trial_cost_reserve_confirmed=True, allowed_accounts="demo-btc",
    )
    payload = request(trades_today=0, trades_week=0)
    payload.market.symbol, payload.market.bid, payload.market.ask, payload.market.spread_pips = symbol, bid, ask, spread
    result = evaluate_risk(payload, fx_settings)
    assert result.allowed and result.risk_pct == .02
    assert fx_settings.rule_trial_strategy_for(symbol) == "fx-rule-trial-v1"
    assert fx_settings.rule_trial_model_reason_for(symbol) == "FX_RULE_TRIAL_NO_ML_PROBABILITY"


def test_fx_trial_needs_a_conservative_cost_reserve_and_both_pairs():
    with pytest.raises(ValueError, match="EURUSD\\+USDJPY"):
        Settings(symbol="EURUSD", symbols="EURUSD", fx_rule_trial_enabled=True, allowed_accounts="demo-btc")
    fx_settings = Settings(
        symbols="EURUSD,USDJPY", fx_rule_trial_enabled=True,
        fx_trial_cost_reserve_confirmed=False, allowed_accounts="demo-btc",
    )
    payload = request(trades_today=0, trades_week=0)
    payload.market.symbol = "EURUSD"
    payload.market.bid, payload.market.ask, payload.market.spread_pips = 1.0800, 1.0801, 1.0
    assert evaluate_risk(payload, fx_settings).reason_codes == ["FX_TRIAL_COST_RESERVE_UNCONFIRMED"]


def test_xau_trial_requires_cost_reserve_and_manual_operating_review():
    xau_settings = Settings(
        symbol="XAUUSD", symbols="XAUUSD", xau_rule_trial_enabled=True,
        xau_trial_cost_model_confirmed=False, allowed_accounts="demo-btc",
    )
    payload = request(trades_today=0, trades_week=0)
    payload.market.symbol = "XAUUSD"
    payload.market.bid, payload.market.ask, payload.market.spread_pips = 4400.0, 4400.4, 4.0
    assert evaluate_risk(payload, xau_settings).reason_codes == ["XAU_TRIAL_COST_MODEL_UNCONFIRMED"]
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        assert operating_allowed(db, xau_settings, "XAUUSD")[1] == "OPERATING_NEWS_MAINTENANCE_REVIEW_REQUIRED"
