from datetime import datetime, timedelta, timezone
from uuid import uuid4

import pytest
from fastapi import Response
from sqlalchemy import func, select

from app.api import signal
from app.config import Settings
from app.db.models import Signal
from app.db.session import SessionLocal
from app.domain.enums import Decision
from app.domain.schemas import AccountSnapshot, Bar, MarketSnapshot, SignalRequest
from app.ml.features import WINDOWS, FeatureVector
from app.strategy import shadow_pullback, strategy_v2


@pytest.fixture
def setup(monkeypatch):
    now = datetime.now(timezone.utc)
    close = now - timedelta(seconds=5)
    def series(count, span):
        return [Bar(time=close - (count - i) * span, open=1.1, high=1.11, low=1.09, close=1.1) for i in range(count)]
    account = AccountSnapshot(login="shadow-test", is_demo=True, balance=100000, equity=100000,
                              initial_balance=100000, account_type="STANDARD")
    request = SignalRequest(account=account, market=MarketSnapshot(
        symbol="EURUSD", bid=1.1000, ask=1.1001, spread_pips=1.0, timestamp_utc=now,
        session_open=True), bars_m15=series(500, timedelta(minutes=15)),
        bars_h1=series(300, timedelta(hours=1)), bars_h4=series(300, timedelta(hours=4)))
    settings = Settings(execution_mode="SHADOW", allowed_accounts="shadow-test", ftmo_account_type="STANDARD",
                        ml_enabled=True, shadow_pullback_enabled=True)
    values = dict(spread_atr_ratio=.05, m15_atr14=.002, spread_pips=1.0, m15_return_1=.004, m15_return_2=.001,
                  m15_atr_percentile=55, h4_ema20_50_atr=.4, h4_ema50_200_atr=.2, h1_ema20_50_atr=.1,
                  h1_rsi14=54, m15_range_atr=1.0, m15_ema9_20_atr=.3, m15_rsi14=58)
    vector = FeatureVector("test", now, values, dict(WINDOWS))
    monkeypatch.setattr(strategy_v2, "build_features", lambda *a, **kw: vector)
    monkeypatch.setattr(strategy_v2, "session_allowed", lambda *a: (True, "SESSION_OK"))
    def missing_model(*args, **kwargs):
        raise FileNotFoundError("NO_CHAMPION_MODEL")
    monkeypatch.setattr(strategy_v2, "score", missing_model)
    monkeypatch.setattr(shadow_pullback, "news_allowed", lambda *a, **kw: (True, "NEWS_CLEAR"))
    return request, settings, values


@pytest.mark.parametrize(("waived", "pnl", "reason"), [(False, 0, "MAX_TRADES_DAY"), (True, 0, "RISK_OK"),
                                                       (True, 600, "DAILY_PROFIT_LOCK"), (True, -600, "DAILY_RISK_LOCK")])
def test_count_waiver_preserves_daily_targets(setup, waived, pnl, reason):
    from app.risk.engine import evaluate_risk

    req, _, _ = setup
    req.account.login = "1515383827"
    req.account.trades_today, req.account.trades_week, req.account.realized_pnl_today = 8, 15, pnl
    if waived:
        req.account.consecutive_losses_day, req.account.consecutive_losses = 2, 4
    cfg = Settings(execution_mode="DEMO_AUTO", allowed_accounts=req.account.login, ftmo_stage="FREE_TRIAL",
                   ftmo_account_type="STANDARD", risk_per_trade_pct=.01, max_open_risk_pct=.01,
                   demo_pullback_enabled=True, demo_pullback_waive_counts=waived)
    assert reason in evaluate_risk(req, cfg).reason_codes


def test_waiver_exempts_only_scoped_guardian_count_locks():
    from app.db.models import RiskLock
    from app.services.journal import account_hash
    from app.services.runtime_guard import active_risk_locks

    now = datetime.now(timezone.utc)
    login = "1515383827"
    cfg = Settings(execution_mode="DEMO_AUTO", allowed_accounts=login, ftmo_stage="FREE_TRIAL",
                   ftmo_account_type="STANDARD", risk_per_trade_pct=.01, max_open_risk_pct=.01,
                   demo_pullback_enabled=True, demo_pullback_waive_counts=True)
    identity = account_hash(login)
    rows = [
        ("DAILY_LOSS_STREAK_LOCK", {"account_hash": identity, "source": "guardian"}),
        ("GLOBAL_LOSS_LOCK", {"account_hash": identity, "source": "guardian"}),
        ("MAX_TRADES_DAY", {"account_hash": identity, "source": "guardian"}),
        ("DAILY_RISK_LOCK", {"account_hash": identity, "source": "guardian"}),
        ("DAILY_PROFIT_LOCK", {"account_hash": identity, "source": "guardian"}),
        ("DAILY_LOSS_STREAK_LOCK", {"account_hash": account_hash("other"), "source": "guardian"}),
        ("MANUAL_PAUSE", {}),
    ]
    with SessionLocal() as db:
        for kind, meta in rows:
            db.add(RiskLock(type=kind, activated_at=now, reason="waiver-test", lock_metadata=meta))
        db.flush()
        q = select(RiskLock.type).where(RiskLock.reason == "waiver-test", active_risk_locks(cfg, now))
        assert set(db.scalars(q)) == {"DAILY_RISK_LOCK", "DAILY_PROFIT_LOCK", "DAILY_LOSS_STREAK_LOCK", "MANUAL_PAUSE"}
        db.rollback()


def test_demo_pullback_signs_only_confirmed_setup(setup, monkeypatch):
    from app.services.signing import canonical_instruction, sign_instruction

    req, _, values = setup
    req.account.login = "1515383827"
    cfg = Settings(execution_mode="DEMO_AUTO", allowed_accounts=req.account.login,
                   ftmo_stage="FREE_TRIAL", ftmo_account_type="STANDARD", risk_per_trade_pct=0.01,
                   max_open_risk_pct=0.01, demo_pullback_enabled=True)
    monkeypatch.setattr(strategy_v2, "news_allowed", lambda *a, **kw: (True, "NEWS_CLEAR"))
    values.update(m15_return_1=.002, m15_return_2=.001)
    result = strategy_v2.decide_v2(req, cfg).response
    assert result.execute_allowed and result.strategy_version == "pullback-demo-v1" and result.risk_pct <= .01
    payload = canonical_instruction(result.signal_id, req.account.login, req.market.symbol, result.decision.value,
                                    result.risk_pct, result.stop_distance_price, result.take_profit_distance_price,
                                    result.expires_at)
    assert result.trade_signature == sign_instruction(payload + "|pullback-demo-v1", cfg.trade_hmac_secret)
    values["m15_return_1"] = -.001
    blocked = strategy_v2.decide_v2(req, cfg).response
    assert not blocked.execute_allowed and not blocked.trade_signature


@pytest.mark.parametrize("side", ["BUY", "SELL"])
def test_tracks_entry_quotes_and_costs_even_if_model_unavailable(setup, side):
    req, cfg, values = setup
    if side == "SELL":
        for name in ("h4_ema20_50_atr", "h4_ema50_200_atr", "h1_ema20_50_atr",
                     "m15_ema9_20_atr", "m15_return_1", "m15_return_2"):
            values[name] *= -1
    result = strategy_v2.decide_v2(req, cfg).response
    assert result.decision == Decision.SKIP and result.reason_codes == ["NO_CHAMPION_MODEL"]
    plan = result.shadow_rule
    assert result.shadow_rule_reason == "SHADOW_PULLBACK_OBSERVED"
    assert plan.decision == side and plan.entry_price == (req.market.ask if side == "BUY" else req.market.bid)
    assert plan.entry_bid == req.market.bid and plan.entry_ask == req.market.ask
    sign = 1 if side == "BUY" else -1
    assert plan.target_price == pytest.approx(plan.entry_price + sign * .002 * .60)
    assert plan.stop_price == pytest.approx(plan.entry_price - sign * .002 * .45)
    assert plan.estimated_cost_r == pytest.approx((.0001 + .00001) / (.002 * .45))
    assert plan.as_of >= plan.quote_at == req.market.timestamp_utc
    assert plan.expires_at == req.bars_m15[-1].time + timedelta(minutes=495)
    assert not plan.execute_allowed and not result.execute_allowed and result.trade_signature is None


@pytest.mark.parametrize(("block", "reason"), [
    ("trigger", "PULLBACK_NOT_CONFIRMED"), ("news", "HIGH_IMPACT_NEWS"), ("cost", "PULLBACK_TARGET_WITHIN_COST"),
    ("late", "PULLBACK_ENTRY_WINDOW_CLOSED"), ("account", "PULLBACK_ACCOUNT_NOT_ALLOWED"),
    ("session", "BROKER_SESSION_CLOSED"), ("delayed", "PULLBACK_ENTRY_WINDOW_CLOSED"),
])
def test_reject_reasons_preserve_model_verdict(setup, monkeypatch, block, reason):
    req, cfg, values = setup
    if block == "delayed":
        req.bars_m15[-1].time -= timedelta(seconds=70)
        req.market.timestamp_utc -= timedelta(seconds=70)
    elif block == "trigger":
        values["m15_return_2"] = values["m15_return_1"] + .001
    elif block == "news":
        monkeypatch.setattr(shadow_pullback, "news_allowed", lambda *a, **kw: (False, "HIGH_IMPACT_NEWS"))
    elif block == "cost":
        cfg.label_tp_atr_mult = .01
    elif block == "late":
        req.market.timestamp_utc += timedelta(minutes=2)
    elif block == "account":
        cfg.allowed_accounts = "different-login"
    elif block == "session":
        req.market.session_open = False
    response = strategy_v2.decide_v2(req, cfg).response
    assert response.shadow_rule is None and response.shadow_rule_reason == reason
    assert response.reason_codes == ["NO_CHAMPION_MODEL"]


@pytest.mark.parametrize(("mode","enabled"), [("DEMO_AUTO",True),("DRY_RUN",True),("SHADOW",False)])
def test_forward_rule_requires_explicit_shadow_mode(setup, mode, enabled):
    req, cfg, _ = setup
    cfg = Settings(execution_mode=mode, allowed_accounts=cfg.allowed_accounts, ftmo_account_type="STANDARD",
                   ml_enabled=True, shadow_pullback_enabled=enabled)
    result = strategy_v2.decide_v2(req, cfg).response
    assert not result.execute_allowed and result.trade_signature is None
    assert result.shadow_rule is None and result.shadow_rule_reason is None


def test_one_immutable_observation_on_request_retry_and_risk_block(setup, monkeypatch):
    req, cfg, _ = setup
    monkeypatch.setattr(signal, "get_settings", lambda: cfg)
    monkeypatch.setattr(signal, "ingest_signal_bars", lambda *a: None)
    key = f"demo-pullback-test-{uuid4()}"
    with SessionLocal() as db:
        def call(idempotency_key):
            headers = Response()
            result = signal.create_signal(req, headers, idempotency_key, db, None)
            assert "X-Trade-Signature" not in headers.headers
            return result
        first = call(key)
        assert first.shadow_rule is not None
        req.market.ask += .001
        assert call(key).model_dump() == first.model_dump()
        assert db.scalar(select(func.count()).select_from(Signal).where(Signal.idempotency_key == key)) == 1
        req.account.positions_count = 1
        blocked = call(key + "-position")
        assert blocked.shadow_rule is None
        assert blocked.shadow_rule_reason == "POSITION_ALREADY_OPEN"
