from app.config import Settings
from app.domain.enums import Decision
from app.strategy.baseline_v1 import evaluate
from app.strategy.indicators import Features


def bullish_features() -> Features:
    return Features(
        h4_ema50=1.11,
        h4_ema200=1.10,
        h1_ema20=1.1050,
        h1_ema50=1.1040,
        atr14=0.0010,
        rsi14=56,
        atr_percentile=50,
        close=1.1055,
        current_low=1.1051,
        current_high=1.1060,
        previous_low=1.1049,
        previous_high=1.1057,
        last_5_returns_atr=[0.1, -0.1, 0.2, 0.1, 0.1],
    )


def test_baseline_buy_candidate_and_atr_stop():
    result = evaluate(bullish_features(), 0.8, 0.0001, Settings())
    assert result.decision == Decision.BUY
    assert result.stop_distance_price == 0.0008
    assert result.take_profit_distance_price == 0.0008


def test_spread_is_hard_filter():
    result = evaluate(bullish_features(), 2.0, 0.0001, Settings())
    assert result.decision == Decision.SKIP
    assert result.reason_codes == ["SPREAD_TOO_WIDE"]
