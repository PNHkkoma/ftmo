from datetime import datetime, timezone

from sqlalchemy import select

from app.db.models import OperatingNotice


def operating_allowed(db, settings, symbol, now=None):
    now = now or datetime.now(timezone.utc)
    notices = db.scalars(select(OperatingNotice).where(
        OperatingNotice.symbol.in_([symbol, "*"]), OperatingNotice.starts_at <= now,
        OperatingNotice.ends_at > now,
    )).all()
    if any(item.action == "BLOCK" for item in notices):
        return False, "OPERATOR_EVENT_BLOCK"
    if settings.rule_trial_enabled_for(symbol):
        if not any(item.action == "REVIEW" for item in notices):
            return False, "OPERATING_NEWS_MAINTENANCE_REVIEW_REQUIRED"
    return True, "OPERATING_OK"
