from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from uuid import uuid4

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from pydantic import ValidationError
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import Session

from app.api.signal import replay_signal
from app.config import Settings
from app.db.models import MarketBar
from app.db.session import Base
from app.domain.enums import Decision, ExecutionMode
from app.domain.instruments import get_instrument
from app.domain.schemas import AccountSnapshot, Bar, BarBatch, ExecutionReport, MarketSnapshot, SignalResponse
from app.main import app
from app.risk.engine import evaluate_risk
from app.risk.execution_guard import filled_risk_breach
from app.risk.model_guard import model_allowed
from app.risk.news_guard import news_allowed
from app.services import execution_lease
from app.services.journal import account_hash
from app.services.market_data import ingest_bars
from app.services.runtime_guard import runtime_allowed


def request(symbol="EURUSD", **account_values):
    prices = {"EURUSD": (1.1, 1.10008, 0.8), "USDJPY": (150, 150.01, 1), "XAUUSD": (2500, 2500.2, 2)}
    bid, ask, spread = prices[symbol]
    return SimpleNamespace(
        account=AccountSnapshot(
            login="demo-123", is_demo=True, balance=100000, equity=100000, initial_balance=100000, **account_values
        ),
        market=MarketSnapshot(
            symbol=symbol, bid=bid, ask=ask, spread_pips=spread, timestamp_utc=datetime.now(timezone.utc)
        ),
        position=None,
    )


@pytest.mark.parametrize("symbol,pip", [("EURUSD", 0.0001), ("USDJPY", 0.01), ("XAUUSD", 0.1)])
def test_explicit_symbol_pips_and_shared_risk(symbol, pip):
    settings = Settings()
    assert get_instrument(symbol).pip_size == pip
    result = evaluate_risk(request(symbol), settings)
    assert result.allowed
    assert result.risk_pct <= settings.max_open_risk_pct


def test_unknown_symbol_and_empty_allowlist_are_invalid_config():
    with pytest.raises(ValueError):
        Settings(symbols="EURUSD,UNKNOWNUSD")
    with pytest.raises(ValueError):
        Settings(symbols="")


@pytest.mark.parametrize("field", ["positions_count", "pending_orders_count", "open_risk_pct"])
def test_account_wide_exposure_blocks_every_instrument(field):
    for symbol in ("EURUSD", "USDJPY", "XAUUSD"):
        assert not evaluate_risk(request(symbol, **{field: 1}), Settings()).allowed


def test_spread_cannot_be_underreported_or_use_forex_pip_for_gold():
    data = request("XAUUSD")
    data.market.spread_pips = 0.01
    assert evaluate_risk(data, Settings()).reason_codes == ["SPREAD_UNIT_MISMATCH"]
    data.market.ask = 2500.8
    data.market.spread_pips = 8
    assert evaluate_risk(data, Settings()).reason_codes == ["SPREAD_TOO_HIGH"]


@pytest.mark.parametrize("value", [float("nan"), float("inf"), -1, 0])
def test_nonfinite_or_nonpositive_bars_are_rejected(value):
    with pytest.raises(ValidationError):
        Bar(time=datetime.now(timezone.utc), open=value, high=2, low=1, close=1.5)


def test_nonfinite_account_pnl_is_rejected():
    with pytest.raises(ValidationError):
        request(realized_pnl_today=float("nan"))


def test_order_must_fit_remaining_daily_risk_budget():
    result = evaluate_risk(request(realized_pnl_today=-500), Settings())
    assert result.reason_codes == ["INSUFFICIENT_REMAINING_RISK_BUDGET"]


def test_auto_requires_ml_and_paid_modes_never_pass_runtime():
    db = SimpleNamespace(scalar=lambda _: None)
    settings = Settings(execution_mode=ExecutionMode.DEMO_AUTO, ml_enabled=False, allowed_accounts="demo-123")
    assert model_allowed(settings, None) == (False, "ML_REQUIRED_FOR_AUTO")
    assert runtime_allowed(db, settings) == (False, "ML_REQUIRED_FOR_AUTO")
    for mode in (ExecutionMode.PAID_EVALUATION, ExecutionMode.FUNDED):
        assert runtime_allowed(db, Settings(execution_mode=mode)) == (False, "NON_DEMO_MODE_UNSUPPORTED")


def test_account_reservation_is_atomic_and_shared_across_symbols(monkeypatch):
    class FakeRedis:
        def __init__(self):
            self.values = {}

        def set(self, key, value, *, nx, ex):
            assert nx and ex >= 60
            if key in self.values:
                return False
            self.values[key] = value
            return True

        def get(self, key):
            return self.values.get(key)

    client = FakeRedis()
    monkeypatch.setattr(execution_lease, "_client", lambda _: client)
    db = SimpleNamespace(scalar=lambda _: None)
    settings = Settings()
    assert execution_lease.reserve_execution(db, settings, "123", "gold-signal")[0]
    assert not execution_lease.reserve_execution(db, settings, "123", "yen-signal")[0]
    assert not execution_lease.reserve_execution(db, settings, "123", "euro-signal")[0]
    assert execution_lease.owns_execution(settings, "123", "gold-signal")
    assert not execution_lease.owns_execution(settings, "123", "euro-signal")
    assert execution_lease.reserve_execution(db, settings, "456", "other-account-signal")[0]


def test_reservation_fails_closed_when_redis_is_unavailable(monkeypatch):
    def unavailable(_):
        raise ConnectionError("offline")

    monkeypatch.setattr(execution_lease, "_client", unavailable)
    assert execution_lease.reserve_execution(SimpleNamespace(scalar=lambda _: None), Settings(), "123", "abc") == (
        False,
        "REDIS_LOCK_SERVICE_UNAVAILABLE",
    )


def test_persisted_unreconciled_position_blocks_even_after_lease_expires():
    result = execution_lease.reserve_execution(SimpleNamespace(scalar=lambda _: 1), Settings(), "123", "abc")
    assert result == (False, "ACCOUNT_POSITION_UNRECONCILED")


def test_expired_executable_replay_loses_authorization(monkeypatch):
    monkeypatch.setattr("app.api.signal.runtime_allowed", lambda *_: (True, "OK"))
    payload = request()
    settings = Settings(execution_mode=ExecutionMode.DEMO_AUTO, allowed_accounts="demo-123")
    response = SignalResponse(
        decision=Decision.BUY,
        signal_id=uuid4(),
        expires_at=datetime.now(timezone.utc) - timedelta(seconds=1),
        execute_allowed=True,
        trade_signature="previous-signature",
        execution_mode=ExecutionMode.DEMO_AUTO,
        reason_codes=["OK"],
    )
    existing = SimpleNamespace(
        account_hash=account_hash(payload.account.login), symbol="EURUSD", response=response.model_dump()
    )
    result = replay_signal(existing, payload, settings, None)
    assert result.decision == Decision.SKIP
    assert result.reason_codes == ["SIGNAL_EXPIRED"]
    assert not result.execute_allowed and result.trade_signature is None


def test_replay_key_cannot_be_reused_for_another_symbol():
    response = SignalResponse(decision=Decision.SKIP, signal_id=uuid4(), reason_codes=["NO_SETUP"])
    existing = SimpleNamespace(account_hash=account_hash("demo-123"), symbol="EURUSD", response=response.model_dump())
    with pytest.raises(HTTPException) as error:
        replay_signal(existing, request("USDJPY"), Settings(), None)
    assert error.value.status_code == 409


def test_readiness_is_authenticated_and_does_not_claim_unverified_auto():
    with TestClient(app) as client:
        assert client.get("/v1/readiness").status_code == 401
        response = client.get(
            "/v1/readiness", headers={"X-Bot-Secret": "test-only-secret-that-is-longer-than-32-bytes"}
        )
    assert response.status_code == 200
    data = response.json()
    assert not data["auto_entry_ready"]
    assert not data["demo_account_snapshot_verified"]
    assert set(data["symbols"]) == {"XAUUSD", "USDJPY", "EURUSD"}
    assert data["maximum_concurrent_positions"] == 1
    assert data["account_wide_risk_cap_pct"] == 0.2
    assert "login" not in data and "account" not in data


def test_news_calendar_uses_yen_currency_and_rejects_invalid_dates(tmp_path):
    now = datetime.now(timezone.utc)
    path = tmp_path / "news.csv"
    path.write_text(
        f"currency,impact,event_time_utc,updated_at\nJPY,HIGH,{now.isoformat()},{now.isoformat()}\n",
        encoding="utf-8",
    )
    settings = Settings(news_calendar_path=path)
    assert news_allowed(now, settings, symbol="USDJPY") == (False, "HIGH_IMPACT_NEWS")
    assert news_allowed(now, settings, symbol="EURUSD")[0]
    path.write_text("currency,impact,event_time_utc,updated_at\nJPY,HIGH,invalid,invalid\n", encoding="utf-8")
    assert news_allowed(now, settings, symbol="USDJPY") == (False, "NEWS_CALENDAR_INVALID")


def test_auto_requires_present_calendar_when_local_guard_selected(tmp_path):
    settings = Settings(execution_mode=ExecutionMode.DEMO_AUTO, news_calendar_path=tmp_path / "absent.csv")
    assert news_allowed(datetime.now(timezone.utc), settings) == (False, "NEWS_CALENDAR_MISSING")


def test_market_storage_keeps_symbols_separate_and_deduplicates_batch():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    candle = Bar(time=datetime.now(timezone.utc) - timedelta(hours=1), open=1, high=2, low=0.5, close=1.5)
    with Session(engine) as db:
        for symbol in ("EURUSD", "USDJPY", "XAUUSD"):
            batch = BarBatch(symbol=symbol, timeframe="M15", bars=[candle, candle])
            assert ingest_bars(db, batch) == 1
            assert ingest_bars(db, batch) == 0
        assert db.scalar(select(func.count()).select_from(MarketBar)) == 3
    engine.dispose()


def test_market_storage_rejects_unclosed_candles():
    candle = Bar(time=datetime.now(timezone.utc), open=1, high=2, low=0.5, close=1.5)
    with pytest.raises(ValueError, match="UNCLOSED"):
        ingest_bars(None, BarBatch(symbol="EURUSD", timeframe="M15", bars=[candle]))


def test_actual_fill_costs_cannot_exceed_authorized_cash_risk():
    signal = SimpleNamespace(account_snapshot={"initial_balance": 50000, "equity": 50000}, response={"risk_pct": 0.2})
    report = SimpleNamespace(status="FILLED", risk_amount=90, commission=-5)
    assert filled_risk_breach(report, signal, Settings()) is None
    report.risk_amount = 105
    assert filled_risk_breach(report, signal, Settings()) == {
        "authorized_risk_cash": 100,
        "observed_risk_cash": 110,
    }


def test_failed_execution_zero_ids_become_null_not_fake_unique_position():
    report = ExecutionReport(
        signal_id=uuid4(),
        status="FAILED",
        position_id="0",
        order_id="0",
        deal_id="0",
        timestamp=datetime.now(timezone.utc),
    )
    assert report.position_id is None and report.order_id is None and report.deal_id is None
