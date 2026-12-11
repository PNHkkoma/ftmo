"""Identical bounded-window indicators for online and batched offline features."""

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

import numpy as np
import pandas as pd

from app.domain.schemas import Bar
from app.ml import FEATURE_SCHEMA_VERSION

TIMEFRAME_DURATION = {"M15": timedelta(minutes=15), "H1": timedelta(hours=1), "H4": timedelta(hours=4)}
WINDOWS = {"M15": 500, "H1": 300, "H4": 300}
PRICE_COLUMNS = ["open", "high", "low", "close", "tick_volume"]
CANDIDATE_SELECTION = {
    "entry_start_utc": "06:00",
    "entry_end_utc": "17:00",
    "friday_entry_cutoff_utc": "14:00",
    "max_spread_atr_ratio": 0.12,
    "minimum_gap_minutes": 60,
}
MODEL_FEATURE_NAMES = [
    "h4_ema20_50_atr",
    "h4_ema50_200_atr",
    "h4_adx14",
    "h4_atr14",
    "h4_ema20_slope_atr",
    "h1_ema20_50_atr",
    "h1_rsi14",
    "h1_adx14",
    "m15_body_atr",
    "m15_upper_wick_atr",
    "m15_lower_wick_atr",
    "m15_range_atr",
    "m15_ema9_20_atr",
    "m15_ema20_50_atr",
    "m15_rsi14",
    "m15_adx14",
    "m15_atr14",
    "m15_atr_percentile",
    "spread_pips",
    "spread_atr_ratio",
    "hour_utc",
    "day_of_week",
    *[f"m15_return_{n}" for n in (1, 2, 4, 8, 16)],
    *[f"m15_std_{n}" for n in (8, 16, 32)],
    "tick_volume_zscore",
    "london_session",
    "new_york_session",
    "overlap_session",
    "side_buy",
]


@dataclass(frozen=True)
class FeatureVector:
    schema_version: str
    timestamp: datetime
    values: dict[str, float]
    history_lengths: dict[str, int] | None = None


def closed_bar_is_current(open_time, decision_time, timeframe: str):
    """Accept the last closed bar until the following bar closes (scalar or DatetimeIndex)."""
    elapsed = decision_time - open_time
    duration = TIMEFRAME_DURATION[timeframe]
    return (elapsed >= duration) & (elapsed < 2 * duration)


def _frame(bars: list[Bar], timeframe: str, decision_time: datetime) -> pd.DataFrame:
    if not bars or decision_time.tzinfo is None:
        raise ValueError("AWARE_TIMESTAMP_AND_BARS_REQUIRED")
    duration = TIMEFRAME_DURATION[timeframe]
    if any(b.time.tzinfo is None or b.time.astimezone(timezone.utc) + duration > decision_time for b in bars):
        raise ValueError(f"UNCLOSED_OR_FUTURE_{timeframe}_BAR")
    frame = pd.DataFrame([b.model_dump() for b in bars])
    if frame.time.duplicated().any() or not frame.time.is_monotonic_increasing:
        raise ValueError(f"UNSORTED_OR_DUPLICATE_{timeframe}_BAR")
    if not closed_bar_is_current(
        bars[-1].time.astimezone(timezone.utc), decision_time.astimezone(timezone.utc), timeframe
    ):
        raise ValueError(f"STALE_{timeframe}_BARS")
    return frame.iloc[-WINDOWS[timeframe] :].reset_index(drop=True)


def _ewm(values: np.ndarray, alpha: float) -> np.ndarray:
    result = np.empty_like(values, dtype=float)
    result[:, 0] = values[:, 0]
    for index in range(1, values.shape[1]):
        result[:, index] = alpha * values[:, index] + (1 - alpha) * result[:, index - 1]
    return result


def _indicators(windows: np.ndarray) -> dict[str, np.ndarray]:
    high, low, close = windows[:, :, 1], windows[:, :, 2], windows[:, :, 3]
    previous = np.concatenate((close[:, :1], close[:, :-1]), axis=1)
    tr = np.maximum.reduce((high - low, np.abs(high - previous), np.abs(low - previous)))
    tr[:, 0] = high[:, 0] - low[:, 0]
    atr = _ewm(tr, 1 / 14)
    atr[:, :13] = np.nan
    up = np.diff(high, prepend=high[:, :1], axis=1)
    down = -np.diff(low, prepend=low[:, :1], axis=1)
    plus = _ewm(np.where((up > down) & (up > 0), up, 0), 1 / 14)
    minus = _ewm(np.where((down > up) & (down > 0), down, 0), 1 / 14)
    denominator = plus + minus
    dx = np.divide(np.abs(plus - minus) * 100, denominator, out=np.zeros_like(plus), where=denominator > 0)
    delta = np.diff(close, prepend=close[:, :1], axis=1)
    gain, loss = _ewm(np.maximum(delta, 0), 1 / 14), _ewm(np.maximum(-delta, 0), 1 / 14)
    rsi = np.divide(100 * gain, gain + loss, out=np.full_like(gain, 50), where=gain + loss > 0)
    return {
        "atr14": atr,
        "adx14": _ewm(dx, 1 / 14),
        "rsi14": rsi,
        **{f"ema{span}": _ewm(close, 2 / (span + 1)) for span in (9, 20, 50, 200)},
    }


def build_feature_batch(
    m15: np.ndarray,
    h1: np.ndarray,
    h4: np.ndarray,
    decision_times: pd.DatetimeIndex,
    spreads: np.ndarray,
    pip_size: float = 0.0001,
) -> pd.DataFrame:
    """Input [decisions, bars, OHLCV]. Caller supplies closed bars, in order."""
    size = len(decision_times)
    if decision_times.tz is None or not np.isfinite(pip_size) or pip_size <= 0:
        raise ValueError("INVALID_TIMEZONE_OR_PIP_SIZE")
    for window, minimum in ((m15, 100), (h1, 100), (h4, 200)):
        if window.ndim != 3 or window.shape[0] != size or window.shape[1] < minimum or window.shape[2] != 5:
            raise ValueError("INSUFFICIENT_BARS")
        if not np.isfinite(window).all() or (window[:, :, :4] <= 0).any() or (window[:, :, 4] < 0).any():
            raise ValueError("INVALID_BAR_VALUES")
    spreads = np.asarray(spreads, dtype=float)
    if spreads.shape != (size,) or not np.isfinite(spreads).all() or (spreads < 0).any():
        raise ValueError("INVALID_SPREAD")
    m15, h1, h4 = m15[:, -500:], h1[:, -300:], h4[:, -300:]
    m, one, four = _indicators(m15), _indicators(h1), _indicators(h4)
    atr, one_atr, four_atr = m["atr14"][:, -1], one["atr14"][:, -1], four["atr14"][:, -1]
    if not np.isfinite(atr).all() or (atr <= 0).any() or (one_atr <= 0).any() or (four_atr <= 0).any():
        raise ValueError("INVALID_ATR")
    last = m15[:, -1]
    times = decision_times.tz_convert("UTC")
    atr_history = m["atr14"][:, -100:]
    values = {
        "h4_ema20_50_atr": (four["ema20"][:, -1] - four["ema50"][:, -1]) / four_atr,
        "h4_ema50_200_atr": (four["ema50"][:, -1] - four["ema200"][:, -1]) / four_atr,
        "h4_adx14": four["adx14"][:, -1],
        "h4_atr14": four_atr,
        "h4_ema20_slope_atr": (four["ema20"][:, -1] - four["ema20"][:, -4]) / four_atr,
        "h1_ema20_50_atr": (one["ema20"][:, -1] - one["ema50"][:, -1]) / one_atr,
        "h1_rsi14": one["rsi14"][:, -1],
        "h1_adx14": one["adx14"][:, -1],
        "m15_body_atr": np.abs(last[:, 3] - last[:, 0]) / atr,
        "m15_upper_wick_atr": (last[:, 1] - np.maximum(last[:, 0], last[:, 3])) / atr,
        "m15_lower_wick_atr": (np.minimum(last[:, 0], last[:, 3]) - last[:, 2]) / atr,
        "m15_range_atr": (last[:, 1] - last[:, 2]) / atr,
        "m15_ema9_20_atr": (m["ema9"][:, -1] - m["ema20"][:, -1]) / atr,
        "m15_ema20_50_atr": (m["ema20"][:, -1] - m["ema50"][:, -1]) / atr,
        "m15_rsi14": m["rsi14"][:, -1],
        "m15_adx14": m["adx14"][:, -1],
        "m15_atr14": atr,
        "m15_atr_percentile": np.sum(atr_history <= atr[:, None], axis=1)
        / np.sum(np.isfinite(atr_history), axis=1)
        * 100,
        "spread_pips": spreads,
        "spread_atr_ratio": spreads * pip_size / atr,
        "hour_utc": times.hour.astype(float),
        "day_of_week": times.weekday.astype(float),
    }
    close = m15[:, :, 3]
    for n in (1, 2, 4, 8, 16):
        values[f"m15_return_{n}"] = close[:, -1] / close[:, -1 - n] - 1
    returns = close[:, 1:] / close[:, :-1] - 1
    for n in (8, 16, 32):
        values[f"m15_std_{n}"] = returns[:, -n:].std(axis=1, ddof=1)
    volume = m15[:, -50:, 4]
    std = volume.std(axis=1, ddof=1)
    values["tick_volume_zscore"] = (volume[:, -1] - volume.mean(axis=1)) / np.where(std > 0, std, 1)
    values["london_session"] = ((times.hour >= 7) & (times.hour < 16)).astype(float)
    values["new_york_session"] = ((times.hour >= 13) & (times.hour < 22)).astype(float)
    values["overlap_session"] = ((times.hour >= 13) & (times.hour < 16)).astype(float)
    result = pd.DataFrame(values)
    if not np.isfinite(result.to_numpy()).all():
        raise ValueError("NON_FINITE_FEATURE")
    return result


def build_features(
    bars_m15: list[Bar],
    bars_h1: list[Bar],
    bars_h4: list[Bar],
    decision_time: datetime,
    spread_pips: float,
    pip_size: float = 0.0001,
) -> FeatureVector:
    frames = [
        _frame(bars, tf, decision_time)
        for bars, tf in zip((bars_m15, bars_h1, bars_h4), ("M15", "H1", "H4"), strict=True)
    ]
    arrays = [frame[PRICE_COLUMNS].to_numpy(dtype=float)[None, :, :] for frame in frames]
    values = (
        build_feature_batch(*arrays, pd.DatetimeIndex([decision_time]), np.asarray([spread_pips]), pip_size)
        .iloc[0]
        .to_dict()
    )
    return FeatureVector(
        FEATURE_SCHEMA_VERSION,
        decision_time.astimezone(timezone.utc),
        values,
        {timeframe: len(frame) for timeframe, frame in zip(("M15", "H1", "H4"), frames, strict=True)},
    )
