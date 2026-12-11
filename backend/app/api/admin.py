from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.dependencies import authenticate_admin
from app.config import get_settings
from app.db.models import RiskLock
from app.db.session import get_db
from app.ml.registry import load_champion

router = APIRouter(prefix="/v2/admin", dependencies=[Depends(authenticate_admin)])


class PauseRequest(BaseModel):
    reason: str = Field(min_length=8, max_length=500)


@router.get("/status")
def status(db: Session = Depends(get_db)) -> dict:
    settings = get_settings()
    locks = db.scalars(select(RiskLock).where(RiskLock.expires_at.is_(None))).all()
    try:
        champion = load_champion(settings.model_registry_path).model_id
    except (FileNotFoundError, ValueError, KeyError):
        champion = None
    return {
        "execution_mode": settings.execution_mode,
        "demo_only": settings.demo_only,
        "paused": bool(locks),
        "active_locks": [{"type": item.type, "reason": item.reason} for item in locks],
        "champion_model": champion,
    }


@router.post("/pause", status_code=201)
def pause(payload: PauseRequest, db: Session = Depends(get_db)) -> dict:
    existing = db.scalar(select(RiskLock).where(RiskLock.type == "MANUAL_PAUSE", RiskLock.expires_at.is_(None)))
    if existing:
        return {"status": "already_paused"}
    db.add(
        RiskLock(
            type="MANUAL_PAUSE",
            activated_at=datetime.now(timezone.utc),
            reason=payload.reason,
            lock_metadata={"actor": "admin-api"},
        )
    )
    db.commit()
    return {"status": "paused"}


@router.post("/resume")
def resume(db: Session = Depends(get_db)) -> dict:
    locks = db.scalars(select(RiskLock).where(RiskLock.type == "MANUAL_PAUSE", RiskLock.expires_at.is_(None))).all()
    if not locks:
        raise HTTPException(status_code=409, detail="system is not manually paused")
    now = datetime.now(timezone.utc)
    for lock in locks:
        lock.expires_at = now
    db.commit()
    return {"status": "resumed", "released": len(locks)}
