from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import or_, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.api.dependencies import authenticate
from app.config import get_settings
from app.db.models import Order, RiskLock, Signal
from app.db.session import get_db
from app.domain.schemas import ExecutionReport
from app.risk.execution_guard import filled_risk_breach
from app.services.execution_lease import release_execution
from app.services.journal import save_execution

router = APIRouter(prefix="/v1", dependencies=[Depends(authenticate)])


@router.post("/execution-report", status_code=202)
def execution_report(payload: ExecutionReport, db: Session = Depends(get_db)) -> dict:
    try:
        signal = None
        if payload.signal_id is not None:
            signal = db.scalar(select(Signal).where(Signal.id == str(payload.signal_id)))
            if signal is None:
                raise HTTPException(status_code=404, detail="unknown signal_id")
        elif payload.status == "CLOSED":
            signal = db.scalar(select(Signal).join(Order).where(Order.mt5_position_id == payload.position_id))
        if payload.status == "FILLED" and signal.final_decision == "SKIP":
            raise HTTPException(status_code=409, detail="cannot fill a skipped signal")
        try:
            save_execution(db, payload)
        except ValueError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        settings = get_settings()
        breach = filled_risk_breach(payload, signal, settings) if signal else None
        if breach and not db.scalar(select(RiskLock.id).where(
            RiskLock.type == "EXECUTION_RISK_BREACH",
            or_(RiskLock.expires_at.is_(None), RiskLock.expires_at > datetime.now(timezone.utc)),
        ).limit(1)):
            db.add(
                RiskLock(
                    type="EXECUTION_RISK_BREACH",
                    activated_at=datetime.now(timezone.utc),
                    expires_at=None,
                    reason="Actual fill risk exceeded authorized budget; reconcile terminal before resuming",
                    lock_metadata={"account_hash": signal.account_hash, "signal_id": signal.id, **breach},
                )
            )
            db.commit()
        if signal and payload.status in {"CLOSED", "REJECTED"}:
            login = signal.account_snapshot.get("login")
            if login:
                release_execution(settings, login, signal.id)
        return {"accepted": True}
    except SQLAlchemyError as exc:
        db.rollback()
        raise HTTPException(status_code=503, detail="journal unavailable") from exc
