import math

import pytest

from app.services import indicators


def _candle(open_px, high, low, close_px, t=0):
    return {
        "t": int(t),
        "o": open_px,
        "h": high,
        "l": low,
        "c": close_px,
        "v": 100.0,
    }


def test_sma_hand_computed():
    values = [1.0, 2.0, 3.0, 4.0, 5.0]
    assert indicators.sma(values, 3) == [None, None, 2.0, 3.0, 4.0]


def test_sma_short_input_returns_all_none():
    assert indicators.sma([1.0, 2.0], 3) == [None, None]
    assert indicators.sma([], 3) == []


def test_ema_hand_computed():
    result = indicators.ema([10.0, 11.0, 12.0, 13.0], 3)
    assert result[0] is None
    assert result[1] is None
    assert result[2] == pytest.approx(11.0)
    assert result[3] == pytest.approx(12.0)


def test_rsi_hand_computed():
    values = [10.0, 10.5, 10.2, 10.8, 11.2]
    result = indicators.rsi(values, 3)
    assert result[0] is None
    assert result[1] is None
    assert result[2] is None
    assert result[3] == pytest.approx(78.5714285714)
    assert result[4] == pytest.approx(85.0)


def test_rsi_all_gains_is_100():
    values = [float(i) for i in range(1, 8)]
    result = indicators.rsi(values, 3)
    assert result[-1] == 100.0


def test_macd_hand_computed():
    macd_line, signal_line, histogram = indicators.macd(
        [10.0, 11.0, 12.0, 13.0, 14.0], fast=2, slow=3, signal=2
    )
    assert macd_line[0] is None
    assert macd_line[1] is None
    assert signal_line[0] is None
    assert signal_line[1] is None
    assert histogram[0] is None
    assert histogram[1] is None
    for i in (2, 3, 4):
        assert macd_line[i] == pytest.approx(0.5)
    assert signal_line[2] is None
    assert histogram[2] is None
    for i in (3, 4):
        assert signal_line[i] == pytest.approx(0.5)
        assert histogram[i] == pytest.approx(0.0)


def test_bollinger_hand_computed():
    values = [1.0, 2.0, 3.0, 4.0, 5.0]
    upper, middle, lower = indicators.bollinger(values, period=5, num_std=2.0)
    assert upper[0] is None
    assert middle[0] is None
    assert lower[0] is None
    assert middle[4] == pytest.approx(3.0)
    assert upper[4] == pytest.approx(3.0 + 2.0 * math.sqrt(2.0))
    assert lower[4] == pytest.approx(3.0 - 2.0 * math.sqrt(2.0))


def test_atr_hand_computed():
    candles = [
        _candle(9.5, 10.0, 9.0, 9.5),
        _candle(9.5, 10.5, 9.5, 10.0),
        _candle(10.0, 11.0, 10.0, 10.8),
        _candle(10.8, 12.0, 10.5, 11.5),
        _candle(11.5, 11.8, 11.0, 11.2),
    ]
    result = indicators.atr(candles, period=3)
    assert result[0] is None
    assert result[1] is None
    assert result[2] == pytest.approx(1.0)
    assert result[3] == pytest.approx(3.5 / 3.0)
    assert result[4] == pytest.approx((3.5 / 3.0 * 2.0 + 0.8) / 3.0)


def test_pivots_hand_computed():
    candles = [_candle(24.0, 30.0, 20.0, 25.0)]
    p = indicators.pivots(candles)
    assert p["p"] == pytest.approx(25.0)
    assert p["r1"] == pytest.approx(30.0)
    assert p["s1"] == pytest.approx(20.0)
    assert p["r2"] == pytest.approx(35.0)
    assert p["s2"] == pytest.approx(15.0)
    assert p["r3"] == pytest.approx(40.0)
    assert p["s3"] == pytest.approx(10.0)


def test_fibonacci_hand_computed():
    candles = [
        _candle(11.0, 12.0, 10.0, 11.5),
        _candle(11.5, 20.0, 11.0, 19.0),
        _candle(19.0, 19.5, 14.0, 15.0),
    ]
    fib = indicators.fibonacci(candles)
    assert fib["high"] == pytest.approx(20.0)
    assert fib["low"] == pytest.approx(10.0)
    levels = fib["levels"]
    assert levels["0.0"] == pytest.approx(20.0)
    assert levels["1.0"] == pytest.approx(10.0)
    assert levels["0.236"] == pytest.approx(20.0 - 10.0 * 0.236)
    assert levels["0.618"] == pytest.approx(20.0 - 10.0 * 0.618)


def test_swing_points_finds_extremes():
    highs = [1.0, 5.0, 1.0, 3.0, 2.0, 6.0, 1.0]
    candles = [_candle(h - 0.5, h, h - 1.0, h - 0.5, t=i) for i, h in enumerate(highs)]
    swing_highs, swing_lows = indicators.swing_points(candles, lookback=2)
    assert swing_highs == [1, 5]
    assert swing_lows == [6]
