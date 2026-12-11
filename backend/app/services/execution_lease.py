"""Fail-closed account-wide lease shared by all charts and API workers.

Do not release a lease on timeout/FAILED: an unacknowledged broker fill is possible.
An orphan lease requires reconciliation or expires after the maximum holding and
cooldown horizon. The database open-order check remains a second barrier.
"""

from sqlalchemy import select

from app.db.models import Order, Signal
from app.services.journal import account_hash


def _client(settings):
    from redis import Redis

    return Redis.from_url(settings.redis_url, socket_connect_timeout=1, socket_timeout=1)


def _key(login: str) -> str:
    return f"ftmo:account-execution:{account_hash(login)}"


def reserve_execution(db, settings, login: str, signal_id: str) -> tuple[bool, str]:
    open_order = db.scalar(
        select(Order.id)
        .join(Signal)
        .where(Signal.account_hash == account_hash(login), Order.status == "FILLED")
        .limit(1)
    )
    if open_order is not None:
        return False, "ACCOUNT_POSITION_UNRECONCILED"
    ttl = max(
        settings.signal_ttl_seconds,
        settings.absolute_max_hold_minutes * 60 + settings.min_seconds_between_trades + settings.signal_ttl_seconds,
    )
    try:
        if not _client(settings).set(_key(login), signal_id, nx=True, ex=ttl):
            return False, "ACCOUNT_EXECUTION_RESERVED"
    except Exception:
        return False, "REDIS_LOCK_SERVICE_UNAVAILABLE"
    return True, "ACCOUNT_EXECUTION_RESERVED_BY_SIGNAL"


def owns_execution(settings, login: str, signal_id: str) -> bool:
    try:
        owner = _client(settings).get(_key(login))
        return owner in {signal_id, signal_id.encode()}
    except Exception:
        return False


def reservation_count(settings, logins: set[str]) -> int | None:
    try:
        client = _client(settings)
        return sum(client.get(_key(login)) is not None for login in logins)
    except Exception:
        return None


def reservation_details(settings, logins: set[str]) -> dict:
    """Read-only lease evidence for the private operator console."""
    try:
        client = _client(settings)
        accounts = []
        for login in sorted(logins):
            key = _key(login)
            owner = client.get(key)
            if owner is None:
                continue
            accounts.append({
                "account_hash": account_hash(login),
                "owner_signal_id": owner.decode("utf-8", errors="replace") if isinstance(owner, bytes) else str(owner),
                "ttl_seconds": max(-1, int(client.ttl(key))),
            })
        return {"available": True, "accounts": accounts}
    except Exception:
        return {"available": False, "accounts": []}


def release_execution(settings, login: str, signal_id: str) -> bool:
    # Compare-and-delete atomically: a delayed CLOSED report must never release
    # a newer instruction belonging to another symbol.
    script = "if redis.call('get',KEYS[1]) == ARGV[1] then return redis.call('del',KEYS[1]) else return 0 end"
    try:
        return bool(_client(settings).eval(script, 1, _key(login), signal_id))
    except Exception:
        return False
