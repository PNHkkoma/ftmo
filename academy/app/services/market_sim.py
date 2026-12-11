import random

TIMEFRAME_SECONDS = {"M15": 900, "H1": 3600, "H4": 14400, "D1": 86400}
REGIMES = ("auto", "trend_up", "trend_down", "range", "volatile", "shock")

MIN_PRICE = 1800.0
MAX_PRICE = 4500.0
ANCHOR_TS = 1735689600

VOL_PER_TF = {"M15": 0.0008, "H1": 0.0015, "H4": 0.003, "D1": 0.007}
BASE_VOLUME = {"M15": 800, "H1": 2000, "H4": 5000, "D1": 12000}
AUTO_REGIMES = ("trend_up", "trend_down", "range", "volatile")


def _clamp(value: float) -> float:
    return min(max(value, MIN_PRICE), MAX_PRICE)


def _clamp_bar(bar: dict) -> dict:
    return {
        "t": bar["t"],
        "o": round(_clamp(bar["o"]), 2),
        "h": round(_clamp(bar["h"]), 2),
        "l": round(_clamp(bar["l"]), 2),
        "c": round(_clamp(bar["c"]), 2),
        "v": bar["v"],
    }


def simulate_candles(seed: int, timeframe: str, bars: int, regime: str = "auto") -> list[dict]:
    if timeframe not in TIMEFRAME_SECONDS:
        raise ValueError(f"Khung thời gian không hỗ trợ: {timeframe}")
    if regime not in REGIMES:
        raise ValueError(f"Chế độ không hỗ trợ: {regime}")
    if bars <= 0:
        return []
    rng = random.Random(seed)
    if regime == "auto":
        regime = rng.choice(AUTO_REGIMES)
    vol = VOL_PER_TF[timeframe]
    tf_seconds = TIMEFRAME_SECONDS[timeframe]
    base_price = 2700.0 + (seed % 600)
    price = base_price
    drift = 0.0
    if regime == "trend_up":
        drift = 0.3 * vol
    elif regime == "trend_down":
        drift = -0.3 * vol
    noise_scale = 2.5 if regime == "volatile" else 1.0
    revert = 0.15 if regime == "range" else vol
    base_volume = BASE_VOLUME[timeframe]
    candles = []
    for i in range(bars):
        open_price = price
        ret = drift + rng.gauss(0.0, vol) * noise_scale
        ret += (base_price - price) / base_price * revert
        if regime == "shock" and rng.random() < 0.05:
            jump = rng.uniform(0.015, 0.04) * (1.0 if rng.random() < 0.5 else -1.0)
            ret += jump
        close_price = open_price * (1.0 + ret)
        wick = rng.uniform(0.2, 0.9) * vol * 0.5
        high = max(open_price, close_price) * (1.0 + wick)
        low = min(open_price, close_price) * (1.0 - wick)
        volume = int(round(base_volume * rng.uniform(0.6, 1.4) * (1.0 + 8.0 * abs(ret))))
        candles.append(
            {
                "t": ANCHOR_TS + i * tf_seconds,
                "o": open_price,
                "h": high,
                "l": low,
                "c": close_price,
                "v": max(volume, 1),
            }
        )
        price = close_price
    return [_clamp_bar(candle) for candle in candles]
