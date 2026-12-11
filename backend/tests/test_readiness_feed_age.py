from datetime import datetime, timedelta, timezone

from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.api import readiness as readiness_api
from app.config import Settings
from app.db.models import MarketBar
from app.db.session import Base


def test_old_history_is_reported_even_when_all_bar_counts_are_sufficient(monkeypatch):
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    now = datetime.now(timezone.utc)
    monkeypatch.setattr(readiness_api, "get_settings", lambda: Settings(symbols="EURUSD"))
    monkeypatch.setattr(readiness_api, "heartbeat_state", lambda: {})
    with Session(engine) as db:
        for frame, count, minutes in (("M15", 100, 15), ("H1", 100, 60), ("H4", 200, 240)):
            for i in range(count):
                opened = now - timedelta(days=2, minutes=(i + 1) * minutes)
                db.add(MarketBar(
                    symbol="EURUSD", timeframe=frame, open_time_utc=opened, open=1, high=1, low=1,
                    close=1, tick_volume=0, source="test", ingested_at=now,
                ))
        db.commit()
        result = readiness_api.readiness(db)["symbols"]["EURUSD"]
    assert "MARKET_HISTORY_INSUFFICIENT" not in result["blockers"]
    for frame in ("M15", "H1", "H4"):
        assert f"STALE_{frame}_BARS" in result["blockers"]
        assert result["bars"][frame]["latest_close_age_seconds"] >= 2 * 86400
