from dataclasses import dataclass

from app.domain.instruments import get_instrument
from app.domain.schemas import SignalRequest
from app.risk.ftmo_guardian import evaluate_guardian


@dataclass(frozen=True)
class RiskResult:
    allowed: bool
    reason_codes: list[str]
    risk_pct: float | None = None


def evaluate_risk(request: SignalRequest, settings) -> RiskResult:
    if request.market.symbol.upper() not in settings.symbol_allowlist:
        return RiskResult(False, ["INVALID_SYMBOL"])
    symbol = request.market.symbol.upper()
    trial = settings.rule_trial_enabled_for(symbol)
    if settings.has_rule_trial and not trial:
        return RiskResult(False, [settings.rule_trial_research_reason()])
    if request.position is not None or request.account.positions_count:
        return RiskResult(False, ["POSITION_ALREADY_OPEN"])
    if request.account.pending_orders_count:
        return RiskResult(False, ["PENDING_ORDER_EXISTS"])
    if request.account.open_risk_pct > 0:
        return RiskResult(False, ["ACCOUNT_OPEN_RISK_PRESENT"])
    instrument = get_instrument(request.market.symbol)
    actual_spread = (request.market.ask - request.market.bid) / instrument.pip_size
    if abs(actual_spread - request.market.spread_pips) > max(0.02, actual_spread * 0.02):
        return RiskResult(False, ["SPREAD_UNIT_MISMATCH"])
    cap = settings.max_spread_pips if instrument.symbol == "EURUSD" else instrument.max_spread_pips
    if actual_spread > cap:
        return RiskResult(False, ["SPREAD_TOO_HIGH"])
    if trial and not settings.rule_trial_cost_confirmed_for(symbol):
        if symbol == "BTCUSD":
            return RiskResult(False, ["BTC_TRIAL_COST_MODEL_UNCONFIRMED"])
        if symbol == "XAUUSD":
            return RiskResult(False, ["XAU_TRIAL_COST_MODEL_UNCONFIRMED"])
        return RiskResult(False, ["FX_TRIAL_COST_RESERVE_UNCONFIRMED"])
    guardian = evaluate_guardian(
        request.account,
        settings,
        trial_risk_pct=settings.rule_trial_risk_pct_for(symbol) if trial else None,
        trial_cash_cap=settings.rule_trial_cash_cap_for(symbol) if trial else None,
        waive_frequency_caps=(settings.demo_pullback_waive_counts or (symbol == "BTCUSD" and trial)),
        waive_loss_streak=settings.demo_pullback_waive_counts,
    )
    if not guardian.allowed:
        return RiskResult(False, guardian.reason_codes)
    return RiskResult(True, guardian.reason_codes, guardian.risk_pct)
