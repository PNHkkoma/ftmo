from datetime import timedelta

from app.domain.enums import ExecutionMode


def entry_window_allowed(payload, settings, now) -> tuple[bool, str]:
    """Do not reserve an execution lease for a rule-trial candle the EA cannot enter."""
    symbol = payload.market.symbol.upper()
    if not (settings.rule_trial_enabled_for(symbol)
            and settings.execution_mode == ExecutionMode.DEMO_AUTO):
        return True, "ENTRY_WINDOW_NOT_REQUIRED"
    if not payload.bars_m15:
        return False, "RULE_TRIAL_ENTRY_CLOSED_M15_REQUIRED"
    close = payload.bars_m15[-1].time + timedelta(minutes=15)
    age = (now - close).total_seconds()
    if age < settings.bar_close_settle_seconds or age > 60:
        return False, "RULE_TRIAL_ENTRY_WINDOW_CLOSED"
    return True, "RULE_TRIAL_ENTRY_WINDOW_OPEN"
