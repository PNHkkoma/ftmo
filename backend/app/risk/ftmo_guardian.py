from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from app.domain.enums import AccountStage, ExecutionMode
from app.domain.schemas import AccountSnapshot


@dataclass(frozen=True)
class GuardianResult:
    allowed: bool
    reason_codes: list[str]
    risk_pct: float | None = None


def evaluate_guardian(
    account: AccountSnapshot,
    settings,
    *,
    trial_risk_pct: float | None = None,
    trial_cash_cap: float | None = None,
    waive_frequency_caps: bool = False,
    waive_loss_streak: bool = False,
) -> GuardianResult:
    initial = account.initial_balance
    if settings.demo_only and not account.is_demo:
        return GuardianResult(False, ["NON_DEMO_ACCOUNT"])
    if settings.execution_mode.value not in {"DRY_RUN", "SHADOW"} and account.login not in settings.account_allowlist:
        return GuardianResult(False, ["ACCOUNT_NOT_ALLOWLISTED"])
    allowed_stages = {
        ExecutionMode.DEMO_AUTO: {AccountStage.FREE_TRIAL, AccountStage.DEMO},
        ExecutionMode.PAID_EVALUATION: {AccountStage.CHALLENGE, AccountStage.VERIFICATION},
        ExecutionMode.FUNDED: {AccountStage.FUNDED},
    }
    expected = allowed_stages.get(settings.execution_mode)
    if expected is not None and account.stage not in expected:
        return GuardianResult(False, ["ACCOUNT_STAGE_MODE_MISMATCH"])
    if expected is not None and (
        account.stage != settings.ftmo_stage or account.account_type != settings.ftmo_account_type
    ):
        return GuardianResult(False, ["ACCOUNT_PROFILE_MISMATCH"])
    total_loss = max(0, (initial - account.equity) / initial * 100)
    daily_net = account.realized_pnl_today + account.floating_pnl + account.commissions_today + account.swaps_today
    daily_loss = max(0, -daily_net / initial * 100)
    if (
        10 - total_loss <= settings.ftmo_total_emergency_buffer_pct
        or 5 - daily_loss <= settings.ftmo_daily_emergency_buffer_pct
    ):
        return GuardianResult(False, ["FTMO_EMERGENCY_LOCK"])
    if total_loss >= settings.internal_total_drawdown_pct:
        return GuardianResult(False, ["TOTAL_DRAWDOWN_LOCK"])
    if daily_loss >= settings.internal_daily_stop_pct:
        return GuardianResult(False, ["DAILY_RISK_LOCK"])
    if max(0, -account.realized_pnl_week / initial * 100) >= settings.internal_weekly_stop_pct:
        return GuardianResult(False, ["WEEKLY_RISK_LOCK"])
    if daily_net / initial * 100 >= settings.daily_profit_lock_pct:
        return GuardianResult(False, ["DAILY_PROFIT_LOCK"])
    if not waive_loss_streak and account.consecutive_losses_day >= settings.max_consecutive_losses_day:
        return GuardianResult(False, ["DAILY_LOSS_STREAK_LOCK"])
    if not waive_loss_streak and account.consecutive_losses >= settings.max_consecutive_losses_global:
        end = (
            account.last_loss_at + timedelta(hours=settings.global_loss_cooldown_hours)
            if account.last_loss_at
            else None
        )
        if end is None or datetime.now(timezone.utc) < end:
            return GuardianResult(False, ["GLOBAL_LOSS_LOCK"])
    if not waive_frequency_caps and account.trades_today >= settings.max_trades_per_day:
        return GuardianResult(False, ["MAX_TRADES_DAY"])
    if not waive_frequency_caps and account.trades_week >= settings.max_trades_per_week:
        return GuardianResult(False, ["MAX_TRADES_WEEK"])
    if (
        account.last_trade_at
        and (datetime.now(timezone.utc) - account.last_trade_at).total_seconds() < settings.min_seconds_between_trades
    ):
        return GuardianResult(False, ["TRADE_COOLDOWN"])
    risk = settings.risk_per_trade_pct
    if trial_cash_cap is not None and trial_risk_pct is not None:
        risk = min(risk, trial_risk_pct, trial_cash_cap * 100 / account.balance)
    if settings.drawdown_risk_reduction_enabled:
        if total_loss >= 2.2:
            risk = min(risk, 0.10)
        elif total_loss >= 1.5:
            risk = min(risk, 0.15)
    # Risk sizing uses current balance; losses/FTMO budgets use initial balance.
    # A trade must fit the remaining account budget before it is authorized.
    proposed_initial_risk = risk * account.balance / initial
    weekly_loss = max(0, -account.realized_pnl_week / initial * 100)
    remaining = min(
        settings.internal_daily_stop_pct - daily_loss,
        settings.internal_weekly_stop_pct - weekly_loss,
        settings.internal_total_drawdown_pct - total_loss,
        5 - daily_loss - settings.ftmo_daily_emergency_buffer_pct,
        10 - total_loss - settings.ftmo_total_emergency_buffer_pct,
    )
    if proposed_initial_risk > remaining:
        return GuardianResult(False, ["INSUFFICIENT_REMAINING_RISK_BUDGET"])
    return GuardianResult(True, ["RISK_OK"], risk)
