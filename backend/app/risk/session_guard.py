from datetime import datetime, timezone
from zoneinfo import ZoneInfo


def session_allowed(now: datetime, settings, symbol: str = "EURUSD", market=None) -> tuple[bool, str]:
    now = now.astimezone(timezone.utc)
    use_broker_session = symbol == "BTCUSD" or settings.demo_pullback_enabled
    if use_broker_session:
        if (market is None or market.session_open is not True
                or not market.session_close_utc or not market.session_checked_at):
            return False, "BROKER_SESSION_UNVERIFIED"
        age = (datetime.now(timezone.utc) - market.session_checked_at).total_seconds()
        if not -5 <= age <= 120:
            return False, "BROKER_SESSION_STALE"
        if (market.session_close_utc - now).total_seconds() <= 7200:
            return False, "BROKER_CLOSE_BUFFER_2H"
        if symbol == "BTCUSD":
            return True, "BTC_BROKER_SESSION_OK"
    weekday, current = now.weekday(), now.time().replace(tzinfo=None)
    if weekday >= 5:
        return False, "WEEKEND"
    if weekday == 4 and current >= settings.friday_entry_cutoff_utc:
        return False, "FRIDAY_CUTOFF"
    if not use_broker_session and not settings.entry_start_utc <= current < settings.entry_end_utc:
        return False, "OUTSIDE_ENTRY_WINDOW"
    if settings.rollover_start_utc <= current < settings.rollover_end_utc:
        return False, "ROLLOVER_GUARD"
    return True, "BROKER_SESSION_OK" if use_broker_session else "SESSION_OK"


def session_context(now: datetime) -> list[dict]:
    result = []
    for name, zone, start, end in (("Sydney", "Australia/Sydney", 8, 17),
                                   ("Tokyo", "Asia/Tokyo", 9, 18),
                                   ("London", "Europe/London", 8, 17),
                                   ("New York", "America/New_York", 8, 17)):
        local = now.astimezone(ZoneInfo(zone))
        result.append({"name": name, "timezone": zone, "local_time": local.isoformat(),
                       "active": local.weekday() < 5 and start <= local.hour < end,
                       "note": "Context window, not the broker trading schedule; no strategy switch."})
    return result
