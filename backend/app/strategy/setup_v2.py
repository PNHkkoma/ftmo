from app.domain.enums import Decision, Regime


def setup_direction(regime: Regime, values: dict[str, float]) -> Decision:
    h1 = values["h1_ema20_50_atr"]
    if regime == Regime.BULL and h1 > 0 and values["h1_rsi14"] < 70:
        return Decision.BUY
    if regime == Regime.BEAR and h1 < 0 and values["h1_rsi14"] > 30:
        return Decision.SELL
    return Decision.SKIP
