import csv
import importlib.util
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from app.config import Settings
from app.domain.news_calendar import aware_timestamp, broker_day_bounds, event_interval
from app.risk.news_guard import news_allowed

spec = importlib.util.spec_from_file_location(
    "news_all_day_importer", Path(__file__).resolve().parents[2] / "scripts/import_mt5_news.py"
)
importer = importlib.util.module_from_spec(spec)
spec.loader.exec_module(importer)


def all_day_row(day="2026-09-07", source_mode="TENTATIVE", currency="JPY"):
    start, end = broker_day_bounds(day, "FTMO_NY_CLOSE")
    return {
        "event_time_utc": "",
        "currency": currency,
        "impact": "HIGH",
        "updated_at": datetime.now(timezone.utc).isoformat(),
        "event_id": "123",
        "name": "SYNTHETIC_TEST_ONLY",
        "time_mode": "ALL_DAY",
        "block_start_utc": start.isoformat(),
        "block_end_utc": end.isoformat(),
        "source_time_mode": source_mode,
        "broker_date": day,
        "broker_timezone": "FTMO_NY_CLOSE",
        "fixed_utc_offset_minutes": "0",
    }


def write_rows(path, rows):
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)


@pytest.mark.parametrize(
    "day,policy,start,end",
    [
        ("2026-03-08", "FTMO_NY_CLOSE", "2026-03-07T22:00:00Z", "2026-03-08T21:00:00Z"),
        ("2026-11-01", "FTMO_NY_CLOSE", "2026-10-31T21:00:00Z", "2026-11-01T22:00:00Z"),
        ("2026-03-29", "EU_EET_EEST", "2026-03-28T22:00:00Z", "2026-03-29T21:00:00Z"),
        ("2026-10-25", "EU_EET_EEST", "2026-10-24T21:00:00Z", "2026-10-25T22:00:00Z"),
    ],
)
def test_broker_day_bounds_respect_each_dst_boundary(day, policy, start, end):
    assert broker_day_bounds(day, policy) == (aware_timestamp(start), aware_timestamp(end))


def test_fixed_timezone_full_day_and_invalid_offset():
    assert broker_day_bounds("2026-09-07", "FIXED", 180) == broker_day_bounds("2026-09-07", "FTMO_NY_CLOSE")
    with pytest.raises(ValueError, match="offset"):
        broker_day_bounds("2026-09-07", "FIXED", 17)


@pytest.mark.parametrize("source_mode", ["DATE", "NOTIME", "TENTATIVE"])
def test_unknown_time_blocks_entire_broker_day_not_unrelated_currency(tmp_path, source_mode):
    row = all_day_row(source_mode=source_mode)
    path = tmp_path / "calendar.csv"
    write_rows(path, [row])
    settings = Settings(news_calendar_path=path)
    start, end, uncertain = event_interval(row)
    assert uncertain is True
    for now in (start, start + timedelta(hours=12), end - timedelta(seconds=1)):
        assert news_allowed(now, settings, "USDJPY") == (False, "HIGH_IMPACT_NEWS_ALL_DAY")
        assert news_allowed(now, settings, "EURUSD") == (True, "NEWS_CLEAR")
    assert news_allowed(start - timedelta(minutes=11), settings, "USDJPY") == (True, "NEWS_CLEAR")
    assert news_allowed(end + timedelta(minutes=11), settings, "USDJPY") == (True, "NEWS_CLEAR")


@pytest.mark.parametrize(
    "field,value",
    [
        ("broker_date", ""),
        ("broker_timezone", "UNCONFIRMED"),
        ("event_time_utc", "2026-09-07T12:00:00Z"),
        ("source_time_mode", "UNKNOWN"),
        ("block_start_utc", "2026-09-06T21:01:00Z"),
        ("block_end_utc", "2026-09-07T20:59:00Z"),
        ("time_mode", "TENTATIVE"),
    ],
)
def test_malformed_all_day_event_fails_closed(tmp_path, field, value):
    row = all_day_row()
    row[field] = value
    path = tmp_path / "calendar.csv"
    write_rows(path, [row])
    assert news_allowed(datetime.now(timezone.utc), Settings(news_calendar_path=path), "USDJPY") == (
        False,
        "NEWS_CALENDAR_INVALID",
    )


def test_legacy_exact_time_calendar_remains_compatible(tmp_path):
    now = datetime.now(timezone.utc)
    path = tmp_path / "legacy.csv"
    write_rows(
        path,
        [{"currency": "USD", "impact": "HIGH", "event_time_utc": now.isoformat(), "updated_at": now.isoformat()}],
    )
    assert news_allowed(now, Settings(news_calendar_path=path), "XAUUSD") == (False, "HIGH_IMPACT_NEWS")


def export_all_day(tmp_path):
    row = all_day_row()
    row["updated_at"] = "2026-09-05T09:00:00Z"
    metadata = {
        "schema_version": 2,
        "source": "MT5_ECONOMIC_CALENDAR",
        "timezone_confirmed": True,
        "updated_at_utc": row["updated_at"],
        "coverage_start_utc": "2026-09-03T21:00:00Z",
        "coverage_end_utc": "2026-09-19T21:00:00Z",
        "rows": 1,
    }
    (tmp_path / "news_calendar.manifest.json").write_text(json.dumps(metadata), encoding="utf-8")
    write_rows(tmp_path / "news_calendar.csv", [row])
    return row, metadata


def test_importer_preserves_whole_day_and_blank_exact_time(tmp_path):
    export_all_day(tmp_path)
    destination = tmp_path / "published.csv"
    result = importer.sync_news(tmp_path, destination, datetime(2026, 9, 5, 10, tzinfo=timezone.utc))
    assert result["status"] == "UPDATED"
    with destination.open(encoding="utf-8", newline="") as stream:
        row = next(csv.DictReader(stream))
    assert row["event_time_utc"] == ""
    assert row["time_mode"] == "ALL_DAY"
    assert event_interval(row)[2] is True


def test_incomplete_whole_day_cannot_replace_existing_calendar(tmp_path):
    row, _ = export_all_day(tmp_path)
    row["block_end_utc"] = "2026-09-07T09:00:00Z"
    write_rows(tmp_path / "news_calendar.csv", [row])
    destination = tmp_path / "published.csv"
    destination.write_text("PREVIOUS_TRUSTED_EXPORT", encoding="utf-8")
    with pytest.raises(ValueError, match="complete broker day"):
        importer.sync_news(tmp_path, destination, datetime(2026, 9, 5, 10, tzinfo=timezone.utc))
    assert destination.read_text() == "PREVIOUS_TRUSTED_EXPORT"


def test_all_day_interval_must_fit_export_coverage(tmp_path):
    _, metadata = export_all_day(tmp_path)
    metadata["coverage_end_utc"] = "2026-09-07T12:00:00Z"
    (tmp_path / "news_calendar.manifest.json").write_text(json.dumps(metadata), encoding="utf-8")
    with pytest.raises(ValueError, match="outside coverage"):
        importer.sync_news(tmp_path, tmp_path / "published.csv", datetime(2026, 9, 5, 10, tzinfo=timezone.utc))
