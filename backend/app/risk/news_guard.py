import csv
from datetime import datetime, timedelta, timezone

from app.domain.enums import ExecutionMode
from app.domain.instruments import get_instrument
from app.domain.news_calendar import aware_timestamp, event_interval


def news_allowed(now: datetime, settings, symbol: str = "EURUSD") -> tuple[bool, str]:
    if settings.news_guard_mode == "DISABLED":
        return True, "NEWS_GUARD_DISABLED"
    path = settings.news_calendar_path
    required = settings.execution_mode not in {ExecutionMode.DRY_RUN, ExecutionMode.SHADOW}
    if not path.exists():
        return (False, "NEWS_CALENDAR_MISSING") if required else (True, "NEWS_CALENDAR_UNAVAILABLE_OPTIONAL")
    try:
        with path.open(encoding="utf-8-sig", newline="") as stream:
            events = list(csv.DictReader(stream))
        if any(None in event for event in events) or now.tzinfo is None:
            raise ValueError("invalid calendar CSV or decision timestamp")
        updated_values = [aware_timestamp(e["updated_at"]) for e in events]
        intervals = [event_interval(event) for event in events]
    except (OSError, ValueError, KeyError, TypeError, csv.Error):
        return False, "NEWS_CALENDAR_INVALID"
    if not events:
        return (False, "NEWS_CALENDAR_EMPTY") if required else (True, "NEWS_CLEAR")
    updated = min(updated_values)
    if any(value > datetime.now(timezone.utc) + timedelta(minutes=5) for value in updated_values):
        return False, "NEWS_CALENDAR_INVALID"
    if datetime.now(timezone.utc) - updated > timedelta(hours=settings.news_calendar_max_age_hours):
        return (False, "NEWS_CALENDAR_STALE") if required else (True, "NEWS_CALENDAR_STALE_OPTIONAL")
    before = timedelta(minutes=settings.news_block_minutes_before)
    after = timedelta(minutes=settings.news_block_minutes_after)
    try:
        for event, (start, end, uncertain) in zip(events, intervals, strict=True):
            if (
                event["currency"].upper() in get_instrument(symbol).news_currencies
                and event["impact"].upper() == "HIGH"
            ):
                if start - before <= now <= end + after:
                    return False, "HIGH_IMPACT_NEWS_ALL_DAY" if uncertain else "HIGH_IMPACT_NEWS"
    except (ValueError, KeyError, TypeError):
        return False, "NEWS_CALENDAR_INVALID"
    return True, "NEWS_CLEAR"
