from datetime import datetime, timedelta, timezone
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, field_validator, model_validator
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.dependencies import authenticate, authenticate_admin
from app.config import get_settings
from app.db.models import OperatingNotice
from app.db.session import get_db
from app.services.operating_guard import operating_allowed
from app.services.runtime_guard import runtime_allowed

router = APIRouter()


class NoticeInput(BaseModel):
    symbol: str = Field(max_length=20)
    action: Literal["NOTE", "BLOCK", "REVIEW"]
    starts_at: datetime
    ends_at: datetime
    note: str = Field(min_length=8, max_length=2000)
    source: str = Field(min_length=1, max_length=1000)

    @field_validator("starts_at", "ends_at")
    @classmethod
    def aware(cls, value):
        if value.tzinfo is None:
            raise ValueError("explicit timezone required")
        return value.astimezone(timezone.utc)

    @model_validator(mode="after")
    def interval(self):
        duration = self.ends_at - self.starts_at
        if not timedelta(0) < duration <= timedelta(days=14):
            raise ValueError("notice duration must be positive and <=14 days")
        if self.action == "REVIEW" and duration > timedelta(hours=24):
            raise ValueError("news/maintenance reviews expire after at most 24 hours")
        return self


@router.post("/v2/admin/notices", dependencies=[Depends(authenticate_admin)], status_code=201)
def add_notice(value: NoticeInput, db: Session = Depends(get_db)):
    if value.symbol not in get_settings().symbol_allowlist | {"*"}:
        raise HTTPException(400, "INVALID_SYMBOL")
    now = datetime.now(timezone.utc)
    if value.ends_at <= now or (value.action == "REVIEW" and value.starts_at > now + timedelta(seconds=5)):
        raise HTTPException(400, "INVALID_REVIEW_OR_EXPIRED_NOTICE")
    record = OperatingNotice(**value.model_dump(), created_at=now)
    db.add(record)
    db.commit()
    return {"id": record.id, "action": record.action, "ends_at": record.ends_at}


class EntryCheck(BaseModel):
    account: str
    symbol: str


@router.post("/v1/entry-check", dependencies=[Depends(authenticate)])
def entry_check(value: EntryCheck, db: Session = Depends(get_db)):
    settings = get_settings()
    if value.account not in settings.account_allowlist or value.symbol not in settings.symbol_allowlist:
        raise HTTPException(403, "ENTRY_IDENTITY_REJECTED")
    ok, reason = runtime_allowed(db, settings)
    if ok:
        ok, reason = operating_allowed(db, settings, value.symbol)
    return {"entry_allowed": ok, "reason": reason}


def notices_view(db):
    now = datetime.now(timezone.utc)
    rows = db.scalars(select(OperatingNotice).where(OperatingNotice.ends_at > now)
                      .order_by(OperatingNotice.starts_at).limit(100)).all()
    return [{"id": r.id, "symbol": r.symbol, "action": r.action, "note": r.note, "source": r.source,
             "starts_at": r.starts_at.replace(tzinfo=timezone.utc) if r.starts_at.tzinfo is None else r.starts_at,
             "ends_at": r.ends_at.replace(tzinfo=timezone.utc) if r.ends_at.tzinfo is None else r.ends_at}
            for r in rows]
