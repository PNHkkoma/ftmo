from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete, select

from app.api import market_data, observer
from app.config import get_settings
from app.db.models import Order, Signal, TelemetrySample
from app.db.session import SessionLocal
from app.main import app
from app.services.journal import account_hash

VIEW_KEY = "observer-test-only-key-with-at-least-32-characters"
BOT_KEY = "test-only-secret-that-is-longer-than-32-bytes"


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setenv("DASHBOARD_VIEW_SECRET", VIEW_KEY)
    monkeypatch.setenv("ALLOWED_ACCOUNTS", "OBSERVE-TEST")
    get_settings.cache_clear()
    monkeypatch.setattr(market_data, "_heartbeat", {})
    monkeypatch.setattr(market_data, "_unlisted_terminal", None)
    observer._sessions.clear()
    observer._attempts.clear()
    with TestClient(app) as client:
        yield client
    with SessionLocal() as db:
        db.execute(delete(TelemetrySample))
        db.commit()
    get_settings.cache_clear()


def test_console_shell_has_no_credential_and_security_policy(client):
    response = client.get("/ui/")
    assert response.status_code == 200
    assert 'lang="vi"' in response.text
    assert VIEW_KEY not in response.text and BOT_KEY not in response.text
    assert "frame-ancestors 'none'" in response.headers["content-security-policy"]
    script = client.get("/ui/assets/console.js")
    assert script.status_code == 200
    assert "executionBadge" in script.text
    assert client.get("/ui/assets/.env").status_code == 404
    assert client.get("/ui/data").status_code == 401


def test_viewer_cannot_access_bot_or_admin_and_logout_revokes(client):
    response = client.post("/ui/session", json={"secret": VIEW_KEY})
    assert response.status_code == 200
    assert "HttpOnly" in response.headers["set-cookie"]
    assert "SameSite=strict" in response.headers["set-cookie"]
    result = client.get("/ui/data")
    assert result.status_code == 200
    assert result.json()["read_only"] is True
    assert result.json()["observation"] == {}
    assert result.json()["execution"]["backend_auto_armed"] is False
    assert result.json()["execution"]["last_authorized_signal"] is None
    assert result.json()["risk"]["ftmo_daily_room_estimate"] is None
    assert client.get("/v1/dashboard", headers={"X-Bot-Secret": VIEW_KEY}).status_code == 401
    assert client.get("/v2/admin/status", headers={"X-Admin-Secret": VIEW_KEY}).status_code == 401
    assert client.get("/ui/data?symbol=INVALID").status_code == 400
    assert client.get("/ui/data?timeframe=M1").status_code == 422
    client.delete("/ui/session")
    assert client.get("/ui/data").status_code == 401


def test_pullback_panel_shows_replay_but_no_other_accounts_forward_setups(client, monkeypatch, tmp_path):
    monkeypatch.setenv("DASHBOARD_REPORTS_PATH", str(tmp_path))
    monkeypatch.setenv("EXECUTION_MODE", "SHADOW")
    monkeypatch.setenv("SHADOW_PULLBACK_ENABLED", "true")
    get_settings.cache_clear()
    (tmp_path / "pullback-replay.json").write_text(
        '{"strategy":"m15-pullback-reclaim-v1","dashboard":{"selected_trades":2},'
        '"symbols":{"EURUSD":{"common_window_spreads":{"positive_within_cap_fraction":0.5}}}}'
    )
    client.post("/ui/session", json={"secret": VIEW_KEY})
    result = client.get("/ui/data").json()["pullback"]
    assert result["enabled"] and result["forward"] is None and result["latest_scans"] == {}
    assert result["history"] == {"selected_trades": 2, "spread_coverage": {"EURUSD": 0.5}}


def test_login_rejects_bot_key_cross_origin_and_limits_attempts(client):
    assert client.post("/ui/session", json={"secret": VIEW_KEY},
                       headers={"Origin": "https://attacker.invalid"}).status_code == 403
    assert client.post("/ui/session", json={"secret": BOT_KEY}).status_code == 401
    for _ in range(9):
        assert client.post("/ui/session", json={"secret": "bad"}).status_code == 401
    assert client.post("/ui/session", json={"secret": VIEW_KEY}).status_code == 429


def test_disabled_and_expired_viewer(client, monkeypatch):
    client.post("/ui/session", json={"secret": VIEW_KEY})
    for token in observer._sessions:
        observer._sessions[token] = 0
    assert client.get("/ui/data").status_code == 401
    monkeypatch.setenv("DASHBOARD_VIEW_SECRET", "")
    get_settings.cache_clear()
    assert client.post("/ui/session", json={"secret": VIEW_KEY}).status_code == 503


def observation_payload():
    return {"balance": 50000, "equity": 49900, "initial_balance": 50000, "currency": "USD",
            "server": "FTMO-Demo", "leverage": 30, "free_margin": 49000, "history_available": True,
            "realized_pnl_today": -50, "commissions_today": -5, "swaps_today": -2,
            "realized_pnl_week": -57, "trades_today": 1, "trades_week": 1,
            "positions_count": 0, "pending_orders_count": 0, "algo_enabled": False,
            "ea_execution_enabled": False, "broker_timezone_confirmed": True, "quotes": [], "positions": []}


def test_real_observation_persists_and_missing_data_never_becomes_zero(client):
    stamp = datetime.now(timezone.utc)
    body = {"account": "OBSERVE-TEST", "timestamp_utc": stamp.isoformat(), "execution_mode": "DRY_RUN",
            "ea_version": "2.10-monitor", "is_demo": True, "terminal_connected": True,
            "observation": observation_payload()}
    headers = {"X-Bot-Secret": BOT_KEY}
    assert client.post("/v1/market-data/heartbeat", json=body, headers=headers).status_code == 202
    assert client.post("/v1/market-data/heartbeat", json=body, headers=headers).status_code == 202
    with SessionLocal() as db:
        assert len(db.scalars(select(TelemetrySample)).all()) == 1
    client.post("/ui/session", json={"secret": VIEW_KEY})
    result = client.get("/ui/data").json()
    assert result["risk"]["day_net"] == -157
    assert result["risk"]["ftmo_daily_room_estimate"] is None
    assert result["risk"]["ftmo_total_floor"] is None
    assert result["risk"]["initial_balance"] is None
    assert result["risk"]["profile"] is None
    assert result["observed_account"] == "••••TEST"
    assert "OBSERVE-TEST" not in str(result)
    body["account"] = "OTHER"
    assert client.post("/v1/market-data/heartbeat", json=body, headers=headers).status_code == 400
    body["account"] = "OBSERVE-TEST"
    body["timestamp_utc"] = (stamp - timedelta(hours=2)).isoformat()
    assert client.post("/v1/market-data/heartbeat", json=body, headers=headers).status_code == 400


def test_dashboard_waits_during_login_change_and_scopes_journal(client, monkeypatch):
    stamp = datetime.now(timezone.utc)
    headers = {"X-Bot-Secret": BOT_KEY}
    original, replacement = "OBSERVE-TEST", "NEW-9876"
    old_sample = observation_payload()
    old_heartbeat = {"account": original, "timestamp_utc": stamp.isoformat(), "execution_mode": "DRY_RUN",
                     "ea_version": "2.10", "is_demo": True, "terminal_connected": True, "observation": old_sample}
    new_heartbeat = {**old_heartbeat, "account": replacement,
                     "observation": {**old_sample, "currency": "EUR", "equity": 24100}}
    assert client.post("/v1/market-data/heartbeat", json=old_heartbeat, headers=headers).status_code == 202
    client.post("/ui/session", json={"secret": VIEW_KEY})
    with SessionLocal() as db:
        prior = Signal(idempotency_key="observer-prior", account_hash=account_hash(original), timestamp=stamp,
                       symbol="EURUSD", candidate_direction="SKIP", local_features={}, ai_decision="SKIP",
                       risk_decision="SKIP", final_decision="SKIP", reason_codes=[], response={})
        db.add(prior)
        db.flush()
        db.add(Order(signal_id=prior.id, opened_at=stamp, status="CLOSED"))
        db.commit()
        prior_id = prior.id
    try:
        assert len(client.get("/ui/data").json()["orders"]) == 1
        assert client.post("/v1/market-data/heartbeat", json=new_heartbeat, headers=headers).status_code == 400
        waiting = client.get("/ui/data").json()
        assert waiting["observed_account"] is None
        assert waiting["observation"] == {}
        assert waiting["equity_history"] == waiting["orders"] == waiting["signals"] == []
        dashboard = client.get("/v1/dashboard", headers=headers).json()
        assert dashboard["account"]["balance"] is None
        assert dashboard["order_count"] == 0

        # Both logins may still be allowlisted during handover. Two fresh terminals are ambiguous.
        monkeypatch.setenv("ALLOWED_ACCOUNTS", f"{original},{replacement}")
        get_settings.cache_clear()
        assert client.post("/v1/market-data/heartbeat", json=new_heartbeat, headers=headers).status_code == 202
        assert client.get("/ui/data").json()["observed_account"] is None
        # The original terminal's history remains persisted after its heartbeat expires.
        market_data._heartbeat[original]["timestamp_utc"] = (stamp - timedelta(hours=1)).isoformat()
        observed = client.get("/ui/data").json()
        assert observed["observed_account"] == "••••9876"
        assert observed["observation"]["equity"] == 24100
        assert observed["orders"] == observed["signals"] == []
        assert [point["equity"] for point in observed["equity_history"]] == [24100]
        dashboard = client.get("/v1/dashboard", headers=headers).json()
        assert dashboard["account"]["equity"] == 24100
        assert dashboard["order_count"] == dashboard["signal_count"] == 0
        assert dashboard["account"]["ftmo_daily_room_pct"] is None
        basic = {**new_heartbeat, "observation": None}
        assert client.post("/v1/market-data/heartbeat", json=basic, headers=headers).status_code == 202
        assert client.get("/ui/data").json()["observation"] == {}
        assert client.get("/v1/dashboard", headers=headers).json()["account"]["balance"] is None
    finally:
        with SessionLocal() as db:
            db.execute(delete(Order).where(Order.signal_id == prior_id))
            db.execute(delete(Signal).where(Signal.id == prior_id))
            db.commit()


def test_observation_accepts_negative_equity_but_rejects_nonfinite(client):
    from app.domain.telemetry import TerminalObservation

    value = observation_payload()
    value["equity"] = -10
    assert TerminalObservation(**value).equity == -10
    value["equity"] = float("nan")
    with pytest.raises(ValueError):
        TerminalObservation(**value)
