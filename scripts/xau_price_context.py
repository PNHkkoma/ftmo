"""Causal XAUUSD features shared by historical runs and the demo observer."""

from collections.abc import Mapping

import numpy as np
import pandas as pd

from app.domain.enums import Decision
from app.domain.instruments import get_instrument
from app.ml.features import PRICE_COLUMNS, TIMEFRAME_DURATION, WINDOWS, build_feature_batch, closed_bar_is_current
from app.strategy.entry_v2 import entry_aligned
from app.strategy.pullback import confirmed_pullback
from app.strategy.regime_v2 import classify
from app.strategy.setup_v2 import setup_direction

SYMBOL = "XAUUSD"
INSTRUMENT = get_instrument(SYMBOL)
M15 = pd.Timedelta(minutes=15)
PRICE_FEATURES = (
    "h4_ema20_50_atr", "h4_ema50_200_atr", "h4_ema20_slope_atr", "h1_ema20_50_atr",
    "h1_rsi14", "m15_ema9_20_atr", "m15_rsi14", "m15_return_1", "m15_return_4", "m15_return_16",
)
STRUCTURE_FEATURES = (
    "previous_day_high_distance", "previous_day_low_distance", "swing_high_distance", "swing_low_distance",
    "swing_high_slope", "swing_low_slope", "swing_break_up", "swing_break_down",
)
MARKET_FEATURES = (
    "m15_atr_percentile", "m15_std_8", "hour_range_atr", "spread_atr_ratio",
    "tick_volume_zscore", "london_hours", "new_york_hours",
)


def entry_session(times: pd.DatetimeIndex) -> np.ndarray:
    """Project the observed FTMO XAU session using the New York close and DST."""
    ny_wall = times.tz_convert("America/New_York").tz_localize(None)
    broker = ny_wall + pd.Timedelta(hours=7)
    broker_minute = broker.hour * 60 + broker.minute
    utc_minute = times.hour * 60 + times.minute
    return np.asarray(
        (broker.weekday < 5) & (broker_minute >= 65) & (broker_minute < 1310)
        & ~((times.weekday == 4) & (utc_minute >= 840)) & ~((utc_minute >= 1305) & (utc_minute < 1335))
    )


def confirmed_pivots(price: pd.Series, contiguous: pd.Series, *, high: bool):
    # The pivot at t-2 is visible for the first time at the close of t.
    center = price.shift(2)
    neighbors = [price.shift(lag) for lag in (0, 1, 3, 4)]
    differences = [(center - neighbor) if high else (neighbor - center) for neighbor in neighbors]
    found = contiguous & (pd.concat(differences, axis=1).min(axis=1, skipna=False) > 0)
    pivot = center.where(found)
    stamps = pd.Series(price.index, index=price.index) - 2 * M15
    confirmed = pd.DataFrame({"level": pivot, "at": stamps.where(found)})
    previous = confirmed.loc[found].shift().reindex(price.index).ffill()
    latest = confirmed.ffill()
    slope = (latest.level - previous.level) / ((latest["at"] - previous["at"]) / pd.Timedelta(hours=1))
    return latest.level, slope.fillna(0.0)


def structure(m15: pd.DataFrame) -> pd.DataFrame:
    bars = m15.set_index("time")
    ny_wall = bars.index.tz_convert("America/New_York").tz_localize(None)
    broker_days = (ny_wall - pd.Timedelta(hours=17)).normalize()
    previous_days = bars.groupby(broker_days).agg({"high": "max", "low": "min"}).shift()
    previous = previous_days.reindex(broker_days).set_axis(bars.index)
    elapsed = pd.Series(bars.index, index=bars.index).diff()
    contiguous = elapsed.eq(M15).rolling(4).sum().eq(4)
    high, high_slope = confirmed_pivots(bars.high, contiguous, high=True)
    low, low_slope = confirmed_pivots(bars.low, contiguous, high=False)
    high_known, low_known = high.shift(), low.shift()
    prev_close = bars.close.shift()
    return pd.DataFrame(
        {
            "previous_day_high_distance": bars.close - previous.high,
            "previous_day_low_distance": bars.close - previous.low,
            "swing_high_distance": bars.close - high,
            "swing_low_distance": bars.close - low,
            "swing_high_slope": high_slope,
            "swing_low_slope": low_slope,
            "swing_break_up": (elapsed.eq(M15) & (bars.close > high_known) & (prev_close <= high_known)).astype(float),
            "swing_break_down": (elapsed.eq(M15) & (bars.close < low_known) & (prev_close >= low_known)).astype(float),
            "hour_range_atr": (bars.high.rolling(4).max() - bars.low.rolling(4).min()).where(
                elapsed.eq(M15).rolling(3).sum().eq(3)
            ),
        },
        index=bars.index,
    )


def technical_side(values: dict) -> tuple[int, int]:
    side = setup_direction(classify(values), values)
    if not entry_aligned(side, values):
        return 0, 0
    sign = 1 if side == Decision.BUY else -1
    return sign, sign if confirmed_pullback(side, values) else 0


def feature_rows(
    frames: Mapping[str, pd.DataFrame],
    decisions: pd.DatetimeIndex,
    *,
    live_spreads: np.ndarray | None = None,
) -> pd.DataFrame:
    """Construct every complete, causally observable M15 row in the requested decisions."""
    closes = {name: pd.DatetimeIndex(frame.time) + TIMEFRAME_DURATION[name] for name, frame in frames.items()}
    ends = {name: timestamps.searchsorted(decisions, side="right") for name, timestamps in closes.items()}
    valid = np.ones(len(decisions), dtype=bool)
    for name, minimum in WINDOWS.items():
        if len(closes[name]) < minimum:
            return pd.DataFrame()
        valid &= (ends[name] >= minimum) & closed_bar_is_current(
            closes[name][np.maximum(ends[name] - 1, 0)] - TIMEFRAME_DURATION[name], decisions, name
        )
    valid &= closes["M15"][np.maximum(ends["M15"] - 1, 0)] == decisions
    arrays = {name: frame[PRICE_COLUMNS].to_numpy(dtype=float) for name, frame in frames.items()}
    if live_spreads is None:
        bar_spread = frames["M15"].spread_pips.to_numpy(dtype=float)
        spreads = bar_spread[np.maximum(ends["M15"] - 1, 0)]
    else:
        spreads = np.asarray(live_spreads, dtype=float)
        if spreads.shape != (len(decisions),):
            raise ValueError("One observed spread is required per decision")
    valid &= np.isfinite(spreads) & (spreads >= 0)
    selected = np.flatnonzero(valid)
    if not len(selected):
        return pd.DataFrame()

    batches = []
    for batch in np.array_split(selected, (len(selected) + 127) // 128):
        windows = [arrays[name][ends[name][batch, None] - np.arange(count, 0, -1)]
                   for name, count in WINDOWS.items()]
        batch_values = build_feature_batch(*windows, decisions[batch], spreads[batch], INSTRUMENT.pip_size)
        batches.append(batch_values.set_axis(decisions[batch]))
    features = pd.concat(batches)
    price_levels = structure(frames["M15"]).reindex(features.index - M15).set_axis(features.index)
    normalized = [column for column in price_levels if "break" not in column]
    price_levels[normalized] = (
        price_levels[normalized].div(features.m15_atr14, axis=0).clip(lower=-12, upper=12).fillna(0)
    )
    features = features.join(price_levels)
    london = features.index.tz_convert("Europe/London")
    ny = features.index.tz_convert("America/New_York")
    features["london_hours"] = ((london.hour >= 8) & (london.hour < 17)).astype(float)
    features["new_york_hours"] = ((ny.hour >= 8) & (ny.hour < 17)).astype(float)
    technical = np.array([technical_side(row) for row in features.to_dict("records")])
    features["legacy_candidate_side"] = technical[:, 0]
    features["pullback_side"] = technical[:, 1]
    return features


def spread_acceptable(spread_pips, ratio):
    return (spread_pips > 0) & (spread_pips <= INSTRUMENT.max_spread_pips + 1e-8) & (ratio <= 0.12)
