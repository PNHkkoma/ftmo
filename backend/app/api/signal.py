from datetime import datetime, timezone
from uuid import uuid4

from fastapi import APIRouter, Depends, Header, HTTPException, Response
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from app.api.dependencies import authenticate
from app.config import get_settings
from app.db.session import get_db
from app.domain.enums import AIDecision, Decision
from app.domain.schemas import SignalRequest, SignalResponse
from app.risk.engine import RiskResult, evaluate_risk
from app.risk.news_guard import news_allowed
from app.risk.session_guard import session_allowed
from app.risk.trial_costs import trial_cost_reserve_r
from app.services.ai_filter import AIResult, ConfigurableAIFilter, get_ai_filter
from app.services.entry_window import entry_window_allowed
from app.services.execution_lease import owns_execution, reserve_execution
from app.services.journal import account_hash, find_signal, save_signal
from app.services.market_data import ingest_signal_bars
from app.services.operating_guard import operating_allowed
from app.services.rate_limit import enforce_signal_rate_limit
from app.services.runtime_guard import runtime_allowed
from app.services.signal_service import DecisionResult, decide

router = APIRouter(
    prefix="/v1",
    dependencies=[Depends(authenticate), Depends(enforce_signal_rate_limit)],
)


def _replay_block_reason(response, payload, settings, db, now):
    if not response.expires_at or response.expires_at <= now:
        return "SIGNAL_EXPIRED"
    if response.execution_mode != settings.execution_mode:
        return "EXECUTION_MODE_CHANGED"

    if (response.strategy_version == "pullback-demo-v1") != settings.demo_pullback_enabled:
        return "EXECUTION_STRATEGY_CHANGED"
    if settings.demo_pullback_enabled and (payload.account.currency != "USD" or payload.account.initial_balance != 100000
                                          or (response.risk_pct or 0) * payload.account.balance / 100 > 10.000001):
        return "PULLBACK_DEMO_PROFILE_OR_BUDGET_CHANGED"
    symbol = payload.market.symbol
    for check, args in (
        (runtime_allowed, (db, settings)),
        (operating_allowed, (db, settings, symbol)),
        (entry_window_allowed, (payload, settings, now)),
        (session_allowed, (now, settings, symbol, payload.market)),
        (news_allowed, (now, settings, symbol)),
    ):
        allowed, reason = check(*args)
        if not allowed:
            return reason

    risk = evaluate_risk(payload, settings)
    if not risk.allowed:
        return risk.reason_codes[0]
    if response.risk_pct is None or risk.risk_pct is None or not 0 < response.risk_pct <= risk.risk_pct:
        return "SIGNED_RISK_EXCEEDS_CURRENT_LIMIT"
    if settings.rule_trial_enabled_for(symbol):
        stop, take = response.stop_distance_price, response.take_profit_distance_price
        if not stop or not take or stop <= 0 or take <= 0:
            return "INVALID_TRIAL_DISTANCES"
        if take / stop <= trial_cost_reserve_r(payload.market, response.decision, stop, take):
            return "TRIAL_TARGET_WITHIN_COST_RESERVE"
    if not owns_execution(settings, payload.account.login, str(response.signal_id)):
        return "EXECUTION_LEASE_NOT_OWNED"
    return None


def replay_signal(existing, payload, settings, db, http_response=None) -> SignalResponse:
    if existing.account_hash != account_hash(payload.account.login) or existing.symbol != payload.market.symbol:
        raise HTTPException(status_code=409, detail="idempotency key belongs to another account or symbol")
    response = SignalResponse.model_validate(existing.response)
    if not response.execute_allowed:
        return response
    reason = _replay_block_reason(response, payload, settings, db, datetime.now(timezone.utc))
    if reason is None:
        if http_response is not None and response.trade_signature:
            http_response.headers["X-Trade-Signature"] = response.trade_signature
        return response
    return SignalResponse(
        decision=Decision.SKIP,
        signal_id=response.signal_id,
        reason_codes=[reason],
        strategy_version=response.strategy_version,
        execution_mode=settings.execution_mode,
    )


@router.post("/signal", response_model=SignalResponse)
def create_signal(
    payload: SignalRequest,
    http_response: Response,
    x_idempotency_key: str = Header(alias="X-Idempotency-Key", min_length=8, max_length=255),
    db: Session = Depends(get_db),
    ai_filter: ConfigurableAIFilter = Depends(get_ai_filter),
) -> SignalResponse:
    settings = get_settings()
    if payload.market.symbol not in settings.symbol_allowlist:
        raise HTTPException(status_code=400, detail="INVALID_SYMBOL")
    now = datetime.now(timezone.utc)
    timestamp = payload.market.timestamp_utc
    timestamp = timestamp.replace(tzinfo=timezone.utc) if timestamp.tzinfo is None else timestamp
    age = (now - timestamp).total_seconds()
    if age < -5 or age > settings.max_market_data_age_seconds:
        raise HTTPException(status_code=400, detail="stale request timestamp")
    try:
        existing = find_signal(db, x_idempotency_key)
        if existing:
            return replay_signal(existing, payload, settings, db, http_response)
        ingest_signal_bars(db, payload)
        allowed, runtime_reason = runtime_allowed(db, settings)
        if allowed:
            allowed, runtime_reason = operating_allowed(db, settings, payload.market.symbol)
        if allowed:
            allowed, runtime_reason = entry_window_allowed(payload, settings, now)
        if not allowed:
            result_response = SignalResponse(
                decision=Decision.SKIP,
                signal_id=uuid4(),
                reason_codes=[runtime_reason],
                shadow_rule_reason=runtime_reason if settings.shadow_pullback_active else None,
                strategy_version="v2" if payload.bars_m15 else "baseline-v1",
                execution_mode=settings.execution_mode,
            )
            runtime_result = DecisionResult(
                response=result_response,
                features={},
                ai=AIResult(AIDecision.DISABLED, None, "AI_NOT_CALLED"),
                risk=RiskResult(False, [runtime_reason]),
                candidate_direction=Decision.SKIP,
            )
            save_signal(db, key=x_idempotency_key, request=payload, result=runtime_result)
            return result_response
        result = decide(payload, settings, ai_filter)
        result.response.execution_mode = settings.execution_mode
        if settings.shadow_pullback_active and not result.response.shadow_rule_reason:
            result.response.shadow_rule_reason = (result.response.reason_codes[0] if payload.bars_m15
                                                  else "PULLBACK_M15_REQUIRED")
        if result.response.execute_allowed:
            reserved, reason = reserve_execution(db, settings, payload.account.login, str(result.response.signal_id))
            if not reserved:
                result.response.decision = Decision.SKIP
                result.response.execute_allowed = False
                result.response.trade_signature = None
                result.response.reason_codes.append(reason)
        save_signal(db, key=x_idempotency_key, request=payload, result=result)
        if result.response.trade_signature and result.response.execute_allowed:
            http_response.headers["X-Trade-Signature"] = result.response.trade_signature
        return result.response
    except IntegrityError:
        db.rollback()
        existing = find_signal(db, x_idempotency_key)
        if existing:
            return replay_signal(existing, payload, settings, db, http_response)
        return SignalResponse(decision=Decision.SKIP, signal_id=uuid4(), reason_codes=["IDEMPOTENCY_CONFLICT"])
    except SQLAlchemyError:
        db.rollback()
        return SignalResponse(decision=Decision.SKIP, signal_id=uuid4(), reason_codes=["DATABASE_UNAVAILABLE"])
    except ValueError:
        db.rollback()
        return SignalResponse(decision=Decision.SKIP, signal_id=uuid4(), reason_codes=["MARKET_DATA_OR_MODEL_INVALID"])
