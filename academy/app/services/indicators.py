from collections.abc import Sequence

FIB_RATIOS = (0.236, 0.382, 0.5, 0.618, 0.786)


def sma(values: Sequence[float], period: int) -> list[float | None]:
    n = len(values)
    out: list[float | None] = [None] * n
    if period <= 0 or n < period:
        return out
    running = sum(values[:period])
    out[period - 1] = running / period
    for i in range(period, n):
        running += values[i] - values[i - period]
        out[i] = running / period
    return out


def ema(values: Sequence[float], period: int) -> list[float | None]:
    n = len(values)
    out: list[float | None] = [None] * n
    if period <= 0 or n < period:
        return out
    k = 2.0 / (period + 1)
    prev = sum(values[:period]) / period
    out[period - 1] = prev
    for i in range(period, n):
        prev += k * (values[i] - prev)
        out[i] = prev
    return out


def _rsi_point(avg_gain: float, avg_loss: float) -> float:
    if avg_loss <= 0:
        return 100.0 if avg_gain > 0 else 50.0
    rs = avg_gain / avg_loss
    return 100.0 - 100.0 / (1.0 + rs)


def rsi(values: Sequence[float], period: int = 14) -> list[float | None]:
    n = len(values)
    out: list[float | None] = [None] * n
    if period <= 0 or n <= period:
        return out
    gain_sum = 0.0
    loss_sum = 0.0
    for i in range(1, period + 1):
        change = values[i] - values[i - 1]
        if change >= 0:
            gain_sum += change
        else:
            loss_sum -= change
    avg_gain = gain_sum / period
    avg_loss = loss_sum / period
    out[period] = _rsi_point(avg_gain, avg_loss)
    for i in range(period + 1, n):
        change = values[i] - values[i - 1]
        gain = change if change > 0 else 0.0
        loss = -change if change < 0 else 0.0
        avg_gain = (avg_gain * (period - 1) + gain) / period
        avg_loss = (avg_loss * (period - 1) + loss) / period
        out[i] = _rsi_point(avg_gain, avg_loss)
    return out


def macd(
    values: Sequence[float], fast: int = 12, slow: int = 26, signal: int = 9
) -> tuple[list[float | None], list[float | None], list[float | None]]:
    n = len(values)
    fast_line = ema(values, fast)
    slow_line = ema(values, slow)
    macd_line: list[float | None] = [None] * n
    for i in range(n):
        f = fast_line[i]
        s = slow_line[i]
        if f is not None and s is not None:
            macd_line[i] = f - s
    valid = [v for v in macd_line if v is not None]
    offset = n - len(valid)
    signal_values = ema(valid, signal)
    signal_line: list[float | None] = [None] * n
    for j, value in enumerate(signal_values):
        if value is not None:
            signal_line[offset + j] = value
    histogram: list[float | None] = [None] * n
    for i in range(n):
        m = macd_line[i]
        s = signal_line[i]
        if m is not None and s is not None:
            histogram[i] = m - s
    return macd_line, signal_line, histogram


def bollinger(
    values: Sequence[float], period: int = 20, num_std: float = 2.0
) -> tuple[list[float | None], list[float | None], list[float | None]]:
    n = len(values)
    upper: list[float | None] = [None] * n
    middle: list[float | None] = [None] * n
    lower: list[float | None] = [None] * n
    if period <= 0 or n < period:
        return upper, middle, lower
    for i in range(period - 1, n):
        window = values[i - period + 1 : i + 1]
        mean = sum(window) / period
        variance = sum((x - mean) ** 2 for x in window) / period
        deviation = variance**0.5
        middle[i] = mean
        upper[i] = mean + num_std * deviation
        lower[i] = mean - num_std * deviation
    return upper, middle, lower


def atr(candles: Sequence[dict], period: int = 14) -> list[float | None]:
    n = len(candles)
    out: list[float | None] = [None] * n
    if period <= 0 or n <= period:
        return out
    true_ranges: list[float] = []
    prev_close: float | None = None
    for candle in candles:
        high = float(candle["h"])
        low = float(candle["l"])
        close = float(candle["c"])
        if prev_close is None:
            true_ranges.append(high - low)
        else:
            true_ranges.append(
                max(high - low, abs(high - prev_close), abs(low - prev_close))
            )
        prev_close = close
    current = sum(true_ranges[:period]) / period
    out[period - 1] = current
    for i in range(period, n):
        current = (current * (period - 1) + true_ranges[i]) / period
        out[i] = current
    return out


def pivots(candles: Sequence[dict]) -> dict[str, float]:
    if not candles:
        return {}
    candle = candles[-1]
    high = float(candle["h"])
    low = float(candle["l"])
    close = float(candle["c"])
    p = (high + low + close) / 3.0
    return {
        "p": p,
        "r1": 2.0 * p - low,
        "s1": 2.0 * p - high,
        "r2": p + (high - low),
        "s2": p - (high - low),
        "r3": high + 2.0 * (p - low),
        "s3": low - 2.0 * (high - p),
    }


def fibonacci(candles: Sequence[dict]) -> dict:
    if not candles:
        return {"high": None, "low": None, "levels": {}}
    high = max(float(c["h"]) for c in candles)
    low = min(float(c["l"]) for c in candles)
    diff = high - low
    levels: dict[str, float] = {"0.0": high, "1.0": low}
    for ratio in FIB_RATIOS:
        levels[str(ratio)] = high - diff * ratio
    return {"high": high, "low": low, "levels": levels}


def swing_points(candles: Sequence[dict], lookback: int = 5) -> tuple[list[int], list[int]]:
    n = len(candles)
    highs: list[int] = []
    lows: list[int] = []
    for i in range(n):
        start = max(0, i - lookback)
        end = min(n, i + lookback + 1)
        other_highs = [float(candles[j]["h"]) for j in range(start, end) if j != i]
        other_lows = [float(candles[j]["l"]) for j in range(start, end) if j != i]
        high = float(candles[i]["h"])
        low = float(candles[i]["l"])
        if other_highs and high > max(other_highs):
            highs.append(i)
        if other_lows and low < min(other_lows):
            lows.append(i)
    return highs, lows
