from datetime import datetime, timezone

from sqlalchemy import and_, or_, select
from sqlalchemy.orm import Session

from app.db.models import RiskLock
from app.domain.enums import ExecutionMode
from app.services.journal import account_hash

AUTO_MODES = {ExecutionMode.DEMO_AUTO, ExecutionMode.PAID_EVALUATION, ExecutionMode.FUNDED}


def active_risk_locks(settings, now):
    active = or_(RiskLock.expires_at.is_(None), RiskLock.expires_at > now)
    if settings.demo_pullback_waive_counts:
        waived = and_(
            RiskLock.type.in_(("MAX_TRADES_DAY", "MAX_TRADES_WEEK", "DAILY_LOSS_STREAK_LOCK", "GLOBAL_LOSS_LOCK")),
            RiskLock.lock_metadata["source"].as_string() == "guardian",
            RiskLock.lock_metadata["account_hash"].as_string().in_(
                [account_hash(login) for login in settings.account_allowlist]
            ),
        )
        active = and_(active, waived.is_not(True))
    return active


def runtime_allowed(db: Session, settings) -> tuple[bool, str]:
    if settings.execution_mode in {ExecutionMode.PAID_EVALUATION, ExecutionMode.FUNDED}:
        return False, "NON_DEMO_MODE_UNSUPPORTED"
    now = datetime.now(timezone.utc)
    active_lock = db.scalar(
        select(RiskLock.id).where(active_risk_locks(settings, now)).limit(1)
    )
    if active_lock is not None:
        return False, "SYSTEM_PAUSED"
    if settings.execution_mode not in AUTO_MODES:
        return True, "RUNTIME_OK"
    if not settings.ml_enabled:
        return False, "ML_REQUIRED_FOR_AUTO"
    if not settings.account_allowlist:
        return False, "ACCOUNT_ALLOWLIST_EMPTY"
    # Redis is mandatory for account-wide execution arbitration even if a stale
    # deployment environment still contains REQUIRE_REDIS_FOR_AUTO=false.
    try:
        from redis import Redis

        if not Redis.from_url(settings.redis_url, socket_connect_timeout=1, socket_timeout=1).ping():
            return False, "REDIS_LOCK_SERVICE_UNAVAILABLE"
    except Exception:
        return False, "REDIS_LOCK_SERVICE_UNAVAILABLE"
    return True, "RUNTIME_OK"
