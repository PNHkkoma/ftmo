"""Validated native-calendar time semantics, shared by importer and entry guard.

An all-day blackout is not an assertion of an exact publication time.
"""

from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo


def aware_timestamp(value: str) -> datetime:
    if not isinstance(value, str) or not value.strip():
        raise ValueError("calendar requires an explicit timestamp")
    result = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if result.tzinfo is None:
        raise ValueError("calendar timestamp requires timezone")
    return result.astimezone(timezone.utc)


def _localize_unique(wall: datetime, zone) -> datetime:
    candidates = set()
    for fold in (0, 1):
        utc = wall.replace(tzinfo=zone, fold=fold).astimezone(timezone.utc)
        if utc.astimezone(zone).replace(tzinfo=None) == wall:
            candidates.add(utc)
    if len(candidates) != 1:
        raise ValueError("calendar day boundary is ambiguous or nonexistent")
    return candidates.pop()


def broker_day_bounds(day: str, policy: str, fixed_minutes: int = 0) -> tuple[datetime, datetime]:
    calendar_day = date.fromisoformat(day)
    if day != calendar_day.isoformat() or not 2007 <= calendar_day.year <= 2100:
        raise ValueError("calendar broker date is invalid")
    wall = datetime.combine(calendar_day, time.min)
    if policy == "UTC":
        zone = timezone.utc
    elif policy == "FIXED":
        if not -720 <= fixed_minutes <= 840 or fixed_minutes % 15:
            raise ValueError("calendar fixed offset is invalid")
        zone = timezone(timedelta(minutes=fixed_minutes))
    elif policy == "EU_EET_EEST":
        zone = ZoneInfo("Europe/Helsinki")
    elif policy == "FTMO_NY_CLOSE":
        zone = ZoneInfo("America/New_York")
        wall -= timedelta(hours=7)
    else:
        raise ValueError("calendar broker timezone is unconfirmed")
    return _localize_unique(wall, zone), _localize_unique(wall + timedelta(days=1), zone)


def event_interval(row: dict) -> tuple[datetime, datetime, bool]:
    """Return exact event time twice, or an independently validated all-day range."""
    mode = row.get("time_mode", "DATETIME")
    if mode == "DATETIME":
        if row.get("block_start_utc") or row.get("block_end_utc"):
            raise ValueError("exact-time event cannot contain an uncertain interval")
        instant = aware_timestamp(row["event_time_utc"])
        return instant, instant, False
    if mode != "ALL_DAY" or row.get("source_time_mode") not in {"DATE", "NOTIME", "TENTATIVE"}:
        raise ValueError("calendar event time mode is unsupported")
    if row.get("event_time_utc"):
        raise ValueError("all-day event must not invent an exact publication time")
    expected = broker_day_bounds(
        row["broker_date"], row["broker_timezone"], int(row.get("fixed_utc_offset_minutes") or 0)
    )
    actual = aware_timestamp(row["block_start_utc"]), aware_timestamp(row["block_end_utc"])
    if actual != expected:
        raise ValueError("calendar interval does not cover the complete broker day")
    return *actual, True
