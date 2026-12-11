from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.api.dependencies import authenticate
from app.config import get_settings
from app.db.models import TelemetrySample
from app.db.session import get_db
from app.domain.schemas import BarBatch, Heartbeat
from app.services.journal import account_hash
from app.services.market_data import ingest_bars

router = APIRouter(prefix="/v1/market-data", dependencies=[Depends(authenticate)])
_heartbeat: dict[str, dict] = {}
_unlisted_terminal: tuple[str, datetime] | None = None


@router.post("/bars")
def market_bars(batch: BarBatch, db: Session = Depends(get_db)):
    if batch.symbol not in get_settings().symbol_allowlist:
        raise HTTPException(400, "INVALID_SYMBOL")
    try:
        return {"inserted": ingest_bars(db, batch)}
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc


@router.post("/heartbeat", status_code=202)
def heartbeat(value: Heartbeat, db: Session = Depends(get_db)):
    global _unlisted_terminal
    settings = get_settings()
    if value.observation is not None:
        age = (datetime.now(timezone.utc) - value.timestamp_utc).total_seconds()
        if value.account not in settings.account_allowlist or not -5 <= age <= 120:
            if (value.account not in settings.account_allowlist and -5 <= age <= 120
                    and value.is_demo and value.terminal_connected):
                # Suppress the previous login in the dashboards during a terminal handover.
                # Never persist the rejected observation or publish it to readiness.
                _unlisted_terminal = (value.account, value.timestamp_utc)
            raise HTTPException(400, "INVALID_OBSERVATION_ACCOUNT_OR_TIME")
        if any(quote.symbol not in settings.symbol_allowlist for quote in value.observation.quotes):
            raise HTTPException(400, "INVALID_OBSERVATION_SYMBOL")
        identity = account_hash(value.account)
        last = db.scalar(select(TelemetrySample).where(TelemetrySample.account_hash == identity)
                         .order_by(desc(TelemetrySample.timestamp)).limit(1))
        stamp = last.timestamp.replace(tzinfo=timezone.utc) if last and last.timestamp.tzinfo is None else (
            last.timestamp if last else None
        )
        if stamp is None or (value.timestamp_utc - stamp).total_seconds() >= 30:
            db.add(TelemetrySample(account_hash=identity, timestamp=value.timestamp_utc,
                                   payload=value.model_dump(mode="json", exclude={"account"})))
            db.commit()
    _heartbeat[value.account] = value.model_dump(mode="json")
    return {"accepted": True}


def heartbeat_state():
    return _heartbeat.copy()


def current_demo_heartbeat(settings, now: datetime):
    """Select a single connected terminal before displaying account-specific data."""
    if _unlisted_terminal:
        login, seen_at = _unlisted_terminal
        age = (now - seen_at).total_seconds()
        if login not in settings.account_allowlist and age <= settings.max_market_data_age_seconds:
            return None, {}
    connected = []
    for login, heartbeat in heartbeat_state().items():
        if not heartbeat.get("is_demo") or not heartbeat.get("terminal_connected"):
            continue
        timestamp = datetime.fromisoformat(heartbeat["timestamp_utc"].replace("Z", "+00:00"))
        if timestamp.tzinfo is None:
            continue
        age = (now - timestamp).total_seconds()
        if -5 <= age <= settings.max_market_data_age_seconds:
            connected.append((login, heartbeat))
    if len(connected) == 1 and connected[0][0] in settings.account_allowlist:
        return connected[0]
    return None, {}
