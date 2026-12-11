from dataclasses import dataclass

from app.domain.enums import Decision
from app.strategy.indicators import Features


@dataclass(frozen=True)
class Candidate:
    decision: Decision
    stop_distance_price: float | None
    take_profit_distance_price: float | None
    reason_codes: list[str]


def evaluate(features: Features, spread_pips: float, pip_size: float, settings) -> Candidate:
    if spread_pips > settings.max_spread_pips:
        return Candidate(Decision.SKIP, None, None, ["SPREAD_TOO_WIDE"])
    atr_ok = 20 <= features.atr_percentile <= 85
    zone = 0.25 * features.atr14
    pullback_long = any(abs(low - features.h1_ema20) <= zone for low in (features.current_low, features.previous_low))
    pullback_short = any(
        abs(high - features.h1_ema20) <= zone for high in (features.current_high, features.previous_high)
    )

    long_ok = all(
        (
            features.h4_ema50 > features.h4_ema200,
            features.h1_ema20 > features.h1_ema50,
            features.close > features.h1_ema20,
            pullback_long,
            45 <= features.rsi14 <= 68,
            atr_ok,
        )
    )
    short_ok = all(
        (
            features.h4_ema50 < features.h4_ema200,
            features.h1_ema20 < features.h1_ema50,
            features.close < features.h1_ema20,
            pullback_short,
            32 <= features.rsi14 <= 55,
            atr_ok,
        )
    )
    if not long_ok and not short_ok:
        return Candidate(Decision.SKIP, None, None, ["NO_LOCAL_SETUP"])
    minimum = settings.min_stop_pips * pip_size
    maximum = settings.max_stop_pips * pip_size
    stop = min(max(settings.stop_atr_multiplier * features.atr14, minimum), maximum)
    return Candidate(
        Decision.BUY if long_ok else Decision.SELL,
        stop,
        stop * settings.take_profit_r,
        ["LOCAL_SETUP_VALID"],
    )
