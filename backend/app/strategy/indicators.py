from dataclasses import dataclass

import numpy as np
import pandas as pd

from app.domain.schemas import Bar


@dataclass(frozen=True)
class Features:
    h4_ema50: float
    h4_ema200: float
    h1_ema20: float
    h1_ema50: float
    atr14: float
    rsi14: float
    atr_percentile: float
    close: float
    current_low: float
    current_high: float
    previous_low: float
    previous_high: float
    last_5_returns_atr: list[float]

    def as_dict(self) -> dict:
        return self.__dict__.copy()


def _frame(bars: list[Bar]) -> pd.DataFrame:
    return pd.DataFrame([bar.model_dump() for bar in bars]).sort_values("time").reset_index(drop=True)


def _ema(series: pd.Series, span: int) -> pd.Series:
    return series.ewm(span=span, adjust=False).mean()


def _atr(frame: pd.DataFrame, period: int = 14) -> pd.Series:
    previous_close = frame.close.shift(1)
    true_range = pd.concat(
        [(frame.high - frame.low).abs(), (frame.high - previous_close).abs(), (frame.low - previous_close).abs()],
        axis=1,
    ).max(axis=1)
    return true_range.ewm(alpha=1 / period, adjust=False, min_periods=period).mean()


def _rsi(series: pd.Series, period: int = 14) -> pd.Series:
    delta = series.diff()
    gain = delta.clip(lower=0).ewm(alpha=1 / period, adjust=False, min_periods=period).mean()
    loss = (-delta.clip(upper=0)).ewm(alpha=1 / period, adjust=False, min_periods=period).mean()
    relative_strength = gain / loss.replace(0, np.nan)
    return (100 - (100 / (1 + relative_strength))).fillna(100)


def calculate_features(bars_h1: list[Bar], bars_h4: list[Bar]) -> Features:
    h1, h4 = _frame(bars_h1), _frame(bars_h4)
    if len(h1) < 100 or len(h4) < 200:
        raise ValueError("INSUFFICIENT_BARS")

    h1["ema20"], h1["ema50"] = _ema(h1.close, 20), _ema(h1.close, 50)
    h4["ema50"], h4["ema200"] = _ema(h4.close, 50), _ema(h4.close, 200)
    h1["atr14"], h1["rsi14"] = _atr(h1), _rsi(h1.close)
    current_atr = float(h1.atr14.iloc[-1])
    if not np.isfinite(current_atr) or current_atr <= 0:
        raise ValueError("INVALID_ATR")
    atr_window = h1.atr14.dropna().iloc[-100:]
    percentile = float((atr_window <= current_atr).mean() * 100)
    returns = h1.close.diff().iloc[-5:].fillna(0).div(current_atr).tolist()
    last, previous = h1.iloc[-1], h1.iloc[-2]
    return Features(
        h4_ema50=float(h4.ema50.iloc[-1]),
        h4_ema200=float(h4.ema200.iloc[-1]),
        h1_ema20=float(last.ema20),
        h1_ema50=float(last.ema50),
        atr14=current_atr,
        rsi14=float(last.rsi14),
        atr_percentile=percentile,
        close=float(last.close),
        current_low=float(last.low),
        current_high=float(last.high),
        previous_low=float(previous.low),
        previous_high=float(previous.high),
        last_5_returns_atr=[float(v) for v in returns],
    )
