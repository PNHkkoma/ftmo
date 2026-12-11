import hashlib
from datetime import datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.db.models import FeatureVector, ModelPrediction, Order, RiskLock, Signal
from app.domain.schemas import ExecutionReport, SignalRequest, SignalResponse
from app.services.signal_service import DecisionResult


def account_hash(login: str) -> str:
    return hashlib.sha256(login.encode("utf-8")).hexdigest()


def find_signal(db: Session, key: str) -> Signal | None:
    return db.scalar(select(Signal).where(Signal.idempotency_key == key))


def save_signal(db: Session, *, key: str, request: SignalRequest, result: DecisionResult) -> None:
    response: SignalResponse = result.response
    signal = Signal(
        id=str(response.signal_id),
        idempotency_key=key,
        timestamp=request.market.timestamp_utc,
        account_hash=account_hash(request.account.login),
        account_snapshot=request.account.model_dump(mode="json"),
        symbol=request.market.symbol,
        candidate_direction=result.candidate_direction.value,
        local_features=result.features,
        ai_decision=result.ai.decision.value,
        ai_confidence=result.ai.confidence,
        risk_decision="ALLOW" if result.risk.allowed else "SKIP",
        final_decision=response.decision.value,
        reason_codes=response.reason_codes,
        response=response.model_dump(mode="json"),
        feature_schema_version=response.feature_schema_version,
        model_id=response.model_id,
        expected_value_r=response.expected_value_r,
        execution_mode=response.execution_mode.value,
        strategy_version=response.strategy_version,
    )
    db.add(signal)
    if response.strategy_version == "v2" and result.features:
        db.add(
            FeatureVector(
                signal_timestamp=request.market.timestamp_utc,
                symbol=request.market.symbol,
                strategy_version=response.strategy_version,
                feature_schema_version=response.feature_schema_version or "unknown",
                features_json=result.features,
                created_at=datetime.now(timezone.utc),
            )
        )
    if response.model_id and response.model:
        db.add(
            ModelPrediction(
                signal_id=str(response.signal_id),
                model_id=response.model_id,
                model_type="lightgbm",
                raw_probability=float(response.model["p_win"]),
                calibrated_probability=float(response.model["p_win"]),
                decision_threshold=0.62,
                created_at=datetime.now(timezone.utc),
            )
        )
    lock_reasons = {
        "DAILY_RISK_LOCK",
        "DAILY_PROFIT_LOCK",
        "DAILY_LOSS_STREAK_LOCK",
        "MAX_TRADES_DAY",
        "WEEKLY_RISK_LOCK",
        "MAX_TRADES_WEEK",
        "TOTAL_DRAWDOWN_LOCK",
        "GLOBAL_LOSS_LOCK",
        "FTMO_EMERGENCY_LOCK",
    }
    for reason in set(response.reason_codes) & lock_reasons:
        now = datetime.now(timezone.utc)
        active = db.scalar(
            select(RiskLock.id).where(
                RiskLock.type == reason,
                or_(RiskLock.expires_at.is_(None), RiskLock.expires_at > now),
            )
        )
        if active is not None:
            continue
        local = now.astimezone(ZoneInfo("Europe/Prague"))
        expires = None
        if reason in {"DAILY_RISK_LOCK", "DAILY_PROFIT_LOCK", "DAILY_LOSS_STREAK_LOCK", "MAX_TRADES_DAY"}:
            expires = datetime.combine(local.date() + timedelta(days=1), time.min, tzinfo=local.tzinfo).astimezone(
                timezone.utc
            )
        elif reason in {"WEEKLY_RISK_LOCK", "MAX_TRADES_WEEK"}:
            next_monday = local.date() + timedelta(days=7 - local.weekday())
            expires = datetime.combine(next_monday, time.min, tzinfo=local.tzinfo).astimezone(timezone.utc)
        elif reason == "GLOBAL_LOSS_LOCK" and request.account.last_loss_at:
            expires = request.account.last_loss_at + timedelta(hours=48)
        db.add(
            RiskLock(
                type=reason,
                activated_at=now,
                expires_at=expires,
                reason=reason,
                lock_metadata={"account_hash": account_hash(request.account.login), "source": "guardian"},
            )
        )
    db.commit()


def save_execution(db: Session, report: ExecutionReport) -> None:
    if report.status == "CLOSED":
        order = db.scalar(select(Order).where(Order.mt5_position_id == report.position_id))
        if order is None:
            raise ValueError("unknown position_id")
        if order.status == "CLOSED":
            # HTTP retries must not apply the same commission twice.
            if report.deal_id and order.mt5_deal_id and report.deal_id != order.mt5_deal_id:
                raise ValueError("position already closed with another deal; reconciliation required")
            return
        order.status = report.status
        order.mt5_deal_id = report.deal_id or order.mt5_deal_id
        order.closed_at = report.timestamp
        order.pnl = report.pnl
        order.commission += report.commission
        order.pnl_r = (
            (report.pnl + order.commission) / order.risk_amount
            if report.pnl is not None and order.risk_amount
            else report.pnl_r
        )
        order.close_reason = report.close_reason
        order.error_code = report.error_code
        db.commit()
        return
    statuses = ["FILLED", "CLOSED"] if report.status == "FILLED" else [report.status]
    existing = db.scalar(
        select(Order).where(Order.signal_id == str(report.signal_id), Order.status.in_(statuses)).limit(1)
    )
    if existing is not None:
        if report.status == "FILLED" and existing.mt5_position_id != report.position_id:
            raise ValueError("signal already filled for a different position; reconciliation required")
        return
    db.add(
        Order(
            signal_id=str(report.signal_id),
            mt5_order_id=report.order_id,
            mt5_deal_id=report.deal_id,
            mt5_position_id=report.position_id,
            status=report.status,
            side=report.side,
            volume=report.volume,
            risk_amount=report.risk_amount,
            entry=report.fill_price,
            sl=report.sl,
            tp=report.tp,
            commission=report.commission,
            slippage=report.slippage,
            opened_at=report.timestamp,
            closed_at=report.timestamp if report.status == "CLOSED" else None,
            pnl=report.pnl,
            pnl_r=report.pnl_r,
            close_reason=report.close_reason,
            error_code=report.error_code,
        )
    )
    db.commit()
