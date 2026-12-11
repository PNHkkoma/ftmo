"""Identical XAUUSD position sizing and quote-side costs for research variants."""

import math
from dataclasses import dataclass

import numpy as np
import pandas as pd

from app.strategy.pullback import cost_assumptions
from scripts.xau_price_context import INSTRUMENT, M15, SYMBOL

HOLD_BARS = 4
HOLD = HOLD_BARS * M15
SL_ATR = 0.90
TP_ATR = 1.50
CONTRACT = 100.0
LOT_STEP = 0.01
DEFAULT_CASH_RISK = 10.0
SLIPPAGE_PIPS, COMMISSION_RATE = cost_assumptions(SYMBOL)
SLIPPAGE_PRICE = SLIPPAGE_PIPS * INSTRUMENT.pip_size


@dataclass(frozen=True)
class Plan:
    side: int
    entry: float
    stop: float
    target: float
    lot: float
    planned_loss: float
    entry_spread: float


def position_plan(bid: float, ask: float, side: int, atr: float, cash_risk: float) -> Plan | None:
    if (side not in (-1, 1) or not all(map(math.isfinite, (bid, ask, atr, cash_risk)))
            or not (0 < bid < ask and atr > 0 and cash_risk > 0)):
        return None
    reference = ask if side == 1 else bid
    stop = round(reference - side * SL_ATR * atr, 2)
    target = round(reference + side * TP_ATR * atr, 2)
    spread = ask - bid
    fixed_cost = spread + SLIPPAGE_PRICE + COMMISSION_RATE * (reference + target)
    if min(stop, target) <= 0 or abs(target - reference) <= fixed_cost:
        return None
    if (side == 1 and stop >= bid) or (side == -1 and stop <= ask):
        return None
    risk_per_unit = abs(reference - stop) + SLIPPAGE_PRICE + COMMISSION_RATE * (reference + stop)
    steps = math.floor(0.9 * cash_risk / (risk_per_unit * CONTRACT * LOT_STEP))
    if steps < 1:
        return None
    lot = round(steps * LOT_STEP, 2)
    return Plan(
        side, reference + side * SLIPPAGE_PRICE / 2, stop, target, lot, lot * CONTRACT * risk_per_unit, spread
    )


def close_position(plan: Plan, at, quote: float, spread: float, why: str, *, ambiguous: bool = False) -> dict:
    exit_price = quote - plan.side * SLIPPAGE_PRICE / 2
    units = plan.lot * CONTRACT
    fee = (plan.entry + exit_price) * units * COMMISSION_RATE
    net = plan.side * (exit_price - plan.entry) * units - fee
    spread_cost = (plan.entry_spread if plan.side == 1 else spread) * units
    return {
        "side": "BUY" if plan.side == 1 else "SELL",
        "entry": plan.entry,
        "exit": exit_price,
        "sl": plan.stop,
        "tp": plan.target,
        "lot": plan.lot,
        "planned_loss_usd": plan.planned_loss,
        "exit_at": at,
        "reason": why,
        "net_usd": net,
        "net_r": net / plan.planned_loss,
        "incremental_cost_stress_usd": fee + spread_cost + units * SLIPPAGE_PRICE,
        "commission_usd": fee,
        "ambiguous_bar": ambiguous,
    }


def simulate_bar_exit(
    open_times: pd.DatetimeIndex,
    prices: np.ndarray,
    spreads: np.ndarray,
    start: int,
    plan: Plan,
) -> dict:
    """Resolve synthetic bid/ask OHLC, assuming SL first when both levels could be hit."""
    end = start + HOLD_BARS
    for i in range(start, end + 1):
        at = open_times[i]
        # The next bar's final spread is unavailable at the instant its open prints.
        open_spread = plan.entry_spread if i == start else spreads[i - 1]
        bar_spread = spreads[i]
        op, high, low = prices[i, :3]
        ask_exit = plan.side == -1
        open_quote = op + open_spread if ask_exit else op
        if i == end:
            return close_position(plan, at, open_quote, open_spread, "TIME")
        if plan.side * (open_quote - plan.stop) <= 0:
            return close_position(plan, at, open_quote, open_spread, "SL_AT_OPEN")
        if plan.side * (open_quote - plan.target) >= 0:
            return close_position(plan, at, plan.target, open_spread, "TP")
        stop_extreme, target_extreme = (low, high) if plan.side == 1 else (high + bar_spread, low + bar_spread)
        stop_hit = plan.side * (stop_extreme - plan.stop) <= 0
        target_hit = plan.side * (target_extreme - plan.target) >= 0
        if stop_hit:
            return close_position(plan, at + M15, plan.stop, bar_spread, "SL", ambiguous=bool(target_hit))
        if target_hit:
            return close_position(plan, at + M15, plan.target, bar_spread, "TP")
    raise AssertionError("Complete hold period must resolve")
