from dataclasses import dataclass
from enum import StrEnum

import numpy as np


class BarrierLabel(StrEnum):
    WIN = "WIN"
    LOSS = "LOSS"
    TIMEOUT = "TIMEOUT"


def triple_barrier(
    highs,
    lows,
    entry: float,
    atr: float,
    side: str,
    tp_mult=0.60,
    sl_mult=0.45,
    max_bars=32,
    round_trip_cost_price=0.0,
):
    """Legacy v2.1 cost-shifted label; new datasets use physical_barrier_outcome."""
    if atr <= 0 or len(highs) != len(lows) or round_trip_cost_price < 0:
        raise ValueError("invalid label input")
    tp, sl = atr * tp_mult, atr * sl_mult
    if round_trip_cost_price >= sl:
        raise ValueError("cost is too large for stop barrier")
    for high, low in list(zip(highs, lows, strict=True))[:max_bars]:
        win = high >= entry + tp + round_trip_cost_price if side == "BUY" else low <= entry - tp - round_trip_cost_price
        loss = (
            low <= entry - sl + round_trip_cost_price if side == "BUY" else high >= entry + sl - round_trip_cost_price
        )
        if loss:
            return BarrierLabel.LOSS
        if win:
            return BarrierLabel.WIN
    return BarrierLabel.TIMEOUT


@dataclass(frozen=True)
class BarrierOutcome:
    label: BarrierLabel
    gross_r: float
    net_r: float
    cost_r: float
    bars_held: int
    exit_price: float


def physical_barrier_outcome(
    opens,
    highs,
    lows,
    closes,
    entry: float,
    atr: float,
    side: str,
    tp_mult: float = 0.60,
    sl_mult: float = 0.45,
    max_bars: int = 32,
    round_trip_cost_price: float = 0.0,
    commission_rate_per_side: float = 0.0,
) -> BarrierOutcome:
    """Next-bar bid-reference entry; fixed SL/TP, pessimistic same-bar SL.

    Spread/commission/slippage are subtracted from realized R, not used to move
    physical stop/target barriers. This OHLC approximation is NOT a tick fill proof.
    Gap-through stops fill at the worse opening price; favorable gaps cap at target.
    Full timeout horizon is mandatory so unfinished labels cannot leak into train.
    """
    arrays = [np.asarray(value, dtype=float) for value in (opens, highs, lows, closes)]
    if (
        side not in {"BUY", "SELL"}
        or max_bars < 1
        or any(len(value) < max_bars for value in arrays)
        or len({len(value) for value in arrays}) != 1
        or not all(np.isfinite(value).all() for value in arrays)
        or not np.isfinite([entry, atr, tp_mult, sl_mult, round_trip_cost_price, commission_rate_per_side]).all()
        or min(entry, atr, tp_mult, sl_mult) <= 0
        or round_trip_cost_price < 0
        or not 0 <= commission_rate_per_side <= .01
    ):
        raise ValueError("INVALID_BARRIER_INPUT")
    direction = 1 if side == "BUY" else -1
    stop_distance, target_distance = atr * sl_mult, atr * tp_mult
    stop, target = entry - direction * stop_distance, entry + direction * target_distance
    exit_price, held = float(arrays[3][max_bars - 1]), max_bars
    label = BarrierLabel.TIMEOUT
    for i in range(max_bars):
        opening, high, low = (array[i] for array in arrays[:3])
        stop_hit = low <= stop if direction == 1 else high >= stop
        target_hit = high >= target if direction == 1 else low <= target
        if stop_hit:
            exit_price = min(stop, opening) if direction == 1 else max(stop, opening)
            held, label = i + 1, BarrierLabel.LOSS
            break
        if target_hit:
            exit_price, held, label = target, i + 1, BarrierLabel.WIN
            break
    gross_r = direction * (exit_price - entry) / stop_distance
    cost_r = (round_trip_cost_price + (entry + exit_price) * commission_rate_per_side) / stop_distance
    net_r = gross_r - cost_r
    # Target touch that loses after fees must never become a positive label.
    if label == BarrierLabel.WIN and net_r <= 0:
        label = BarrierLabel.LOSS
    return BarrierOutcome(label, float(gross_r), float(net_r), float(cost_r), held, float(exit_price))
