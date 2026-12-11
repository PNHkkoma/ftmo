from dataclasses import dataclass
from datetime import timedelta
from uuid import uuid4

from app.domain.enums import AIDecision, Decision, ExecutionMode
from app.domain.instruments import get_instrument
from app.domain.schemas import SignalRequest, SignalResponse
from app.risk.engine import RiskResult, evaluate_risk
from app.services.ai_filter import AIResult, ConfigurableAIFilter
from app.strategy.baseline_v1 import evaluate
from app.strategy.indicators import calculate_features


@dataclass(frozen=True)
class DecisionResult:
    response: SignalResponse
    features: dict
    ai: AIResult
    risk: RiskResult
    candidate_direction: Decision


def decide(request: SignalRequest, settings, ai_filter: ConfigurableAIFilter) -> DecisionResult:
    if request.bars_m15:
        from app.strategy.strategy_v2 import decide_v2

        return decide_v2(request, settings)
    signal_id = uuid4()
    risk = evaluate_risk(request, settings)
    if settings.execution_mode not in {ExecutionMode.DRY_RUN, ExecutionMode.SHADOW}:
        risk = RiskResult(False, ["V2_M15_DATA_REQUIRED_FOR_AUTO"])
    if not risk.allowed:
        ai = AIResult(AIDecision.DISABLED, None, "AI_NOT_CALLED")
        response = SignalResponse(decision=Decision.SKIP, signal_id=signal_id, reason_codes=risk.reason_codes)
        return DecisionResult(response, {}, ai, risk, Decision.SKIP)
    try:
        features = calculate_features(request.bars_h1, request.bars_h4)
    except ValueError as exc:
        ai = AIResult(AIDecision.DISABLED, None, "AI_NOT_CALLED")
        response = SignalResponse(decision=Decision.SKIP, signal_id=signal_id, reason_codes=[str(exc)])
        return DecisionResult(response, {}, ai, risk, Decision.SKIP)

    candidate = evaluate(features, request.market.spread_pips, get_instrument(request.market.symbol).pip_size, settings)
    if candidate.decision == Decision.SKIP:
        ai = AIResult(AIDecision.DISABLED, None, "AI_NOT_CALLED")
        response = SignalResponse(decision=Decision.SKIP, signal_id=signal_id, reason_codes=candidate.reason_codes)
        return DecisionResult(response, features.as_dict(), ai, risk, Decision.SKIP)

    ai = ai_filter.evaluate(candidate.decision, features)
    if ai.decision == AIDecision.SKIP:
        response = SignalResponse(
            decision=Decision.SKIP,
            signal_id=signal_id,
            reason_codes=candidate.reason_codes + [ai.reason_code],
        )
        return DecisionResult(response, features.as_dict(), ai, risk, candidate.decision)

    expires_at = request.market.timestamp_utc + timedelta(seconds=settings.signal_ttl_seconds)
    response = SignalResponse(
        decision=candidate.decision,
        signal_id=signal_id,
        expires_at=expires_at,
        risk_pct=risk.risk_pct,
        stop_distance_price=candidate.stop_distance_price,
        take_profit_distance_price=candidate.take_profit_distance_price,
        reason_codes=candidate.reason_codes + [ai.reason_code, *risk.reason_codes],
    )
    return DecisionResult(response, features.as_dict(), ai, risk, candidate.decision)
