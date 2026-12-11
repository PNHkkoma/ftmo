from datetime import timedelta
from uuid import uuid4

from app.domain.enums import AIDecision, Decision, ExecutionMode, Regime
from app.domain.instruments import get_instrument
from app.domain.schemas import SignalResponse
from app.ml.features import build_features
from app.ml.inference import accepts, score
from app.risk.engine import evaluate_risk
from app.risk.model_guard import model_allowed
from app.risk.news_guard import news_allowed
from app.risk.session_guard import session_allowed
from app.risk.trial_costs import trial_cost_reserve_r
from app.services.ai_filter import AIResult
from app.services.signal_service import DecisionResult
from app.services.signing import canonical_instruction, sign_instruction
from app.strategy.entry_v2 import entry_aligned
from app.strategy.regime_v2 import classify
from app.strategy.setup_v2 import setup_direction
from app.strategy.shadow_pullback import observe_pullback


def decide_v2(request, settings) -> DecisionResult:
    sid = uuid4()
    disabled = AIResult(AIDecision.DISABLED, None, "LLM_NOT_REQUIRED")
    risk = evaluate_risk(request, settings)
    if not risk.allowed:
        return DecisionResult(
            SignalResponse(decision=Decision.SKIP, signal_id=sid, reason_codes=risk.reason_codes),
            {},
            disabled,
            risk,
            Decision.SKIP,
        )
    allowed, reason = session_allowed(request.market.timestamp_utc, settings, request.market.symbol, request.market)
    if not allowed:
        return DecisionResult(
            SignalResponse(decision=Decision.SKIP, signal_id=sid, reason_codes=[reason]),
            {},
            disabled,
            risk,
            Decision.SKIP,
        )
    try:
        vector = build_features(
            request.bars_m15,
            request.bars_h1,
            request.bars_h4,
            request.market.timestamp_utc,
            request.market.spread_pips,
            pip_size=get_instrument(request.market.symbol).pip_size,
        )
    except ValueError as exc:
        return DecisionResult(
            SignalResponse(decision=Decision.SKIP, signal_id=sid, reason_codes=[str(exc)]),
            {},
            disabled,
            risk,
            Decision.SKIP,
        )
    if vector.values["spread_atr_ratio"] > settings.max_spread_atr_ratio:
        reason = "SPREAD_ATR_TOO_HIGH"
    else:
        reason = None
    regime = classify(vector.values, settings.min_atr_percentile, settings.max_atr_percentile)
    direction = setup_direction(regime, vector.values)
    if reason or direction == Decision.SKIP or not entry_aligned(direction, vector.values):
        if reason:
            codes = [reason]
        elif regime == Regime.HIGH_VOL:
            codes = ["REGIME_HIGH_VOLATILITY"]
        elif regime == Regime.LOW_LIQUIDITY:
            codes = ["REGIME_LOW_LIQUIDITY"]
        elif regime == Regime.RANGE:
            codes = ["H4_TREND_NOT_ALIGNED"]
        elif direction == Decision.SKIP:
            codes = ["H1_SETUP_NOT_ALIGNED"]
        else:
            codes = ["M15_ENTRY_NOT_ALIGNED"]
        return DecisionResult(
            SignalResponse(decision=Decision.SKIP, signal_id=sid, reason_codes=codes, strategy_version="v2"),
            vector.values,
            disabled,
            risk,
            direction,
        )
    result = _qualified_entry(request, settings, sid, disabled, risk, vector, direction)
    if settings.shadow_pullback_active:
        result.response.shadow_rule, result.response.shadow_rule_reason = observe_pullback(
            request, settings, vector, direction
        )
    return result


def _qualified_entry(request, settings, sid, disabled, risk, vector, direction):
    prediction = None
    trial = settings.rule_trial_enabled_for(request.market.symbol)
    demo = settings.demo_pullback_enabled
    if demo:
        account = request.account
        plan, reason = observe_pullback(request, settings, vector, direction)
        if account.initial_balance != 100000 or account.currency != "USD":
            plan, reason = None, "PULLBACK_DEMO_PROFILE_MISMATCH"
        if plan is None:
            return DecisionResult(SignalResponse(decision=Decision.SKIP, signal_id=sid, reason_codes=[reason],
                                                 strategy_version="pullback-demo-v1"), vector.values, disabled, risk, direction)
    if settings.ml_enabled and not trial and not demo:
        try:
            prediction = score(
                vector, settings, symbol=request.market.symbol, side=direction.value, entry_price=request.market.bid
            )
        except Exception as exc:
            return DecisionResult(
                SignalResponse(
                    decision=Decision.SKIP,
                    signal_id=sid,
                    reason_codes=[str(exc)],
                    strategy_version="v2",
                    feature_schema_version=vector.schema_version,
                ),
                vector.values,
                disabled,
                risk,
                direction,
            )
        if not accepts(prediction, settings):
            return DecisionResult(
                SignalResponse(
                    decision=Decision.SKIP,
                    signal_id=sid,
                    reason_codes=["MODEL_OR_EV_REJECT"],
                    strategy_version="v2",
                    feature_schema_version=vector.schema_version,
                ),
                vector.values,
                disabled,
                risk,
                direction,
            )
    ok, model_reason = (True, settings.rule_trial_model_reason_for(request.market.symbol)) if trial else model_allowed(
        settings, prediction, symbol=request.market.symbol
    )
    if demo:
        ok, model_reason = True, "PULLBACK_DEMO_RULE"
    if not ok:
        return DecisionResult(
            SignalResponse(decision=Decision.SKIP, signal_id=sid, reason_codes=[model_reason]),
            vector.values,
            disabled,
            risk,
            direction,
        )
    ok, news_reason = news_allowed(request.market.timestamp_utc, settings, symbol=request.market.symbol)
    if not ok:
        return DecisionResult(
            SignalResponse(decision=Decision.SKIP, signal_id=sid, reason_codes=[news_reason]),
            vector.values,
            disabled,
            risk,
            direction,
        )
    atr = vector.values["m15_atr14"]
    stop = atr * settings.label_sl_atr_mult
    take = atr * settings.label_tp_atr_mult
    if trial:
        reserve_r = trial_cost_reserve_r(request.market, direction, stop, take)
        vector.values["trial_cost_reserve_r"] = reserve_r
        if take / stop <= reserve_r:
            return DecisionResult(
                SignalResponse(
                    decision=Decision.SKIP, signal_id=sid, reason_codes=["TRIAL_TARGET_WITHIN_COST_RESERVE"],
                    strategy_version=settings.rule_trial_strategy_for(request.market.symbol),
                    feature_schema_version=vector.schema_version,
                ),
                vector.values, disabled, risk, direction,
            )
    expires = request.market.timestamp_utc + timedelta(seconds=settings.signal_ttl_seconds)
    execute = settings.execution_mode == ExecutionMode.DEMO_AUTO
    signed_risk = min(risk.risk_pct, 1000.0 / request.account.balance) if demo else risk.risk_pct
    response = SignalResponse(
        decision=direction,
        signal_id=sid,
        expires_at=expires,
        risk_pct=signed_risk,
        stop_distance_price=stop,
        take_profit_distance_price=take,
        reason_codes=["H4_REGIME_OK", "H1_SETUP_OK", "M15_TIMING_OK", model_reason, news_reason, *risk.reason_codes],
        strategy_version="pullback-demo-v1" if demo else (settings.rule_trial_strategy_for(request.market.symbol) if trial else "v2"),
        feature_schema_version=vector.schema_version,
        model_id=prediction.model_id if prediction else None,
        model={"p_win": prediction.p_win, "challenger_p_win": prediction.challenger_p_win} if prediction else None,
        expected_value_r=prediction.expected_value_r if prediction else None,
        execution_mode=settings.execution_mode,
        execute_allowed=execute,
    )
    if execute:
        canonical = canonical_instruction(
            sid, request.account.login, request.market.symbol, direction.value, signed_risk, stop, take, expires
        )
        if demo:
            canonical += "|pullback-demo-v1"
        response.trade_signature = sign_instruction(canonical, settings.trade_hmac_secret)
    return DecisionResult(response, vector.values, disabled, risk, direction)
