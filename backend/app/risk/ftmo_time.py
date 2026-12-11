from datetime import datetime, time
from zoneinfo import ZoneInfo

PRAGUE = ZoneInfo("Europe/Prague")


def ftmo_day_start_utc(moment: datetime) -> datetime:
    local = moment.astimezone(PRAGUE)
    return datetime.combine(local.date(), time.min, tzinfo=PRAGUE).astimezone(ZoneInfo("UTC"))
