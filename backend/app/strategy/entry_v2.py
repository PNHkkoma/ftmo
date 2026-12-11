from app.domain.enums import Decision


def entry_aligned(direction: Decision, values: dict[str, float]) -> bool:
    if values["m15_range_atr"] > 3:
        return False
    if direction == Decision.BUY:
        return values["m15_ema9_20_atr"] > 0 and values["m15_rsi14"] < 72
    if direction == Decision.SELL:
        return values["m15_ema9_20_atr"] < 0 and values["m15_rsi14"] > 28
    return False
