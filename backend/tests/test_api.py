from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient

from app.config import get_settings
from app.main import app


def bars(count: int, hours: int) -> list[dict]:
    start = datetime.now(timezone.utc) - timedelta(hours=count * hours)
    result = []
    for index in range(count):
        close = 1.08 + index * 0.00001
        result.append(
            {
                "time": (start + timedelta(hours=index * hours)).isoformat(),
                "open": close - 0.00005,
                "high": close + 0.0004,
                "low": close - 0.0004,
                "close": close,
                "tick_volume": 100,
            }
        )
    return result


def payload() -> dict:
    now = datetime.now(timezone.utc)
    return {
        "account": {
            "login": "123-demo",
            "is_demo": True,
            "balance": 100000,
            "equity": 100000,
            "initial_balance": 100000,
        },
        "market": {
            "symbol": "EURUSD",
            "bid": 1.1,
            "ask": 1.10008,
            "spread_pips": 0.8,
            "timestamp_utc": now.isoformat(),
        },
        "bars_h1": bars(120, 1),
        "bars_h4": bars(220, 4),
        "position": None,
    }


def headers(key: str) -> dict:
    return {"X-Bot-Secret": get_settings().api_shared_secret, "X-Idempotency-Key": key}


def test_health_is_demo_locked():
    with TestClient(app) as client:
        response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["demo_only"] is True
    assert response.json()["live_trading"] is False


def test_auth_and_idempotency():
    with TestClient(app) as client:
        assert client.post("/v1/signal", json=payload()).status_code == 401
        first = client.post("/v1/signal", headers=headers("account-EURUSD-test-candle"), json=payload())
        second = client.post("/v1/signal", headers=headers("account-EURUSD-test-candle"), json=payload())
    assert first.status_code == 200
    assert second.status_code == 200
    assert first.json()["signal_id"] == second.json()["signal_id"]
