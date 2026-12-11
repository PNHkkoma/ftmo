import importlib.util
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import pytest

spec = importlib.util.spec_from_file_location(
    "ftmo_news_import", Path(__file__).resolve().parents[2] / "scripts/import_mt5_news.py"
)
news = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = news
spec.loader.exec_module(news)


def export(tmp_path):
    metadata = {
        "source": "MT5_ECONOMIC_CALENDAR",
        "timezone_confirmed": True,
        "updated_at_utc": "2026-09-05T09:00:00Z",
        "coverage_start_utc": "2026-09-04T09:00:00Z",
        "coverage_end_utc": "2026-09-19T09:00:00Z",
        "rows": 1,
    }
    (tmp_path / "news_calendar.manifest.json").write_text(json.dumps(metadata), encoding="utf-8")
    (tmp_path / "news_calendar.csv").write_text(
        "event_time_utc,currency,impact,updated_at,event_id,name,time_mode\n"
        "2026-09-07T12:30:00Z,USD,HIGH,2026-09-05T09:00:00Z,123,TEST_FIXTURE,DATETIME\n",
        encoding="utf-8",
    )
    return metadata


def test_native_news_preserves_original_updated_timestamp(tmp_path):
    export(tmp_path)
    destination = tmp_path / "api.csv"
    now = datetime(2026, 9, 5, 10, tzinfo=timezone.utc)
    assert news.sync_news(tmp_path, destination, now)["status"] == "UPDATED"
    assert "2026-09-05T09:00:00Z" in destination.read_text()
    assert news.sync_news(tmp_path, destination, now)["status"] == "UNCHANGED"


@pytest.mark.parametrize("field,value", [("timezone_confirmed", False), ("rows", 2)])
def test_native_news_incomplete_export_does_not_replace_calendar(tmp_path, field, value):
    metadata = export(tmp_path)
    metadata[field] = value
    (tmp_path / "news_calendar.manifest.json").write_text(json.dumps(metadata), encoding="utf-8")
    destination = tmp_path / "api.csv"
    destination.write_text("PREVIOUS_CALENDAR", encoding="utf-8")
    with pytest.raises(ValueError):
        news.sync_news(tmp_path, destination, datetime(2026, 9, 5, 10, tzinfo=timezone.utc))
    assert destination.read_text() == "PREVIOUS_CALENDAR"


def test_native_news_stale_export_cannot_refresh_calendar(tmp_path):
    export(tmp_path)
    with pytest.raises(ValueError, match="stale"):
        news.sync_news(tmp_path, tmp_path / "api.csv", datetime(2026, 9, 7, tzinfo=timezone.utc))
