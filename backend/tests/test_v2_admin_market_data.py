from datetime import datetime, timezone

from fastapi.testclient import TestClient

from app.api import market_data
from app.config import get_settings
from app.main import app

BOT_HEADERS = {"X-Bot-Secret": "test-only-secret-that-is-longer-than-32-bytes"}
ADMIN_HEADERS = {"X-Admin-Secret": "test-only-admin-secret-longer-than-32-bytes"}


def test_heartbeat_is_authenticated_and_visible(monkeypatch):
    monkeypatch.setenv("ALLOWED_ACCOUNTS", "123")
    monkeypatch.setattr(market_data, "_heartbeat", {})
    monkeypatch.setattr(market_data, "_unlisted_terminal", None)
    get_settings.cache_clear()
    with TestClient(app) as client:
        response = client.post(
            "/v1/market-data/heartbeat",
            headers=BOT_HEADERS,
            json={
                "account": "123",
                "timestamp_utc": datetime.now(timezone.utc).isoformat(),
                "execution_mode": "DRY_RUN",
                "ea_version": "2.00",
                "is_demo": True,
                "terminal_connected": True,
            },
        )
        assert response.status_code == 202
        dashboard = client.get("/v1/dashboard", headers=BOT_HEADERS).json()
        assert dashboard["execution"]["ea_heartbeats"]["123"]["ea_version"] == "2.00"
    get_settings.cache_clear()


def test_admin_can_pause_and_resume_but_not_trade():
    with TestClient(app) as client:
        paused = client.post(
            "/v2/admin/pause",
            headers=ADMIN_HEADERS,
            json={"reason": "test maintenance window"},
        )
        assert paused.status_code == 201
        assert client.get("/v2/admin/status", headers=ADMIN_HEADERS).json()["paused"]
        assert client.post("/v2/admin/resume", headers=ADMIN_HEADERS).status_code == 200
        assert client.post("/v2/admin/buy", headers=ADMIN_HEADERS).status_code == 404
