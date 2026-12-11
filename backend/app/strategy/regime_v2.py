from app.domain.enums import Regime


def classify(values: dict[str, float], min_atr: float = 15, max_atr: float = 90) -> Regime:
    percentile = values["m15_atr_percentile"]
    if percentile > max_atr:
        return Regime.HIGH_VOL
    if percentile < min_atr:
        return Regime.LOW_LIQUIDITY
    trend = values["h4_ema20_50_atr"]
    long_term = values["h4_ema50_200_atr"]
    if trend > 0.1 and long_term > 0:
        return Regime.BULL
    if trend < -0.1 and long_term < 0:
        return Regime.BEAR
    return Regime.RANGE
