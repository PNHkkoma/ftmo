from collections.abc import Callable
from dataclasses import dataclass

import pandas as pd


@dataclass(frozen=True)
class Instruction:
    side: str
    stop_distance: float
    take_distance: float
    max_bars: int = 32


@dataclass
class Position:
    instruction: Instruction
    entry_time: pd.Timestamp
    entry: float
    sl: float
    tp: float
    bars_held: int = 0


def run_events(
    m15: pd.DataFrame,
    decision: Callable[[pd.DataFrame], Instruction | None],
    spread_price: float,
    commission_r: float = 0.0,
    slippage_price: float = 0.0,
) -> pd.DataFrame:
    """Chronological M15 replay. The strategy only receives bars known at each close."""
    required = {"time", "open", "high", "low", "close"}
    if not required <= set(m15):
        raise ValueError(f"missing columns: {sorted(required - set(m15))}")
    frame = m15.copy()
    frame["time"] = pd.to_datetime(frame.time, utc=True)
    if frame.time.duplicated().any() or not frame.time.is_monotonic_increasing:
        raise ValueError("chronological unique M15 bars required")
    frame = frame.reset_index(drop=True)
    pending: Instruction | None = None
    position: Position | None = None
    completed: list[dict] = []
    for index, bar in frame.iterrows():
        if pending is not None and position is None:
            adverse_entry = spread_price / 2 + slippage_price
            entry = (
                float(bar.open) + adverse_entry
                if pending.side == "BUY"
                else float(bar.open) - adverse_entry
            )
            position = Position(
                pending,
                bar.time,
                entry,
                entry - pending.stop_distance
                if pending.side == "BUY"
                else entry + pending.stop_distance,
                entry + pending.take_distance
                if pending.side == "BUY"
                else entry - pending.take_distance,
            )
            pending = None
        if position is not None:
            position.bars_held += 1
            if position.instruction.side == "BUY":
                stopped = bar.low <= position.sl
                won = bar.high >= position.tp
            else:
                stopped = bar.high >= position.sl
                won = bar.low <= position.tp
            exit_price = reason = None
            if stopped:  # conservative when both barriers occur in the same bar
                exit_price, reason = position.sl, "SL"
            elif won:
                exit_price, reason = position.tp, "TP"
            elif position.bars_held >= position.instruction.max_bars:
                exit_price, reason = float(bar.close), "TIME"
            if exit_price is not None:
                adverse_exit = spread_price / 2 + slippage_price
                exit_price = (
                    exit_price - adverse_exit
                    if position.instruction.side == "BUY"
                    else exit_price + adverse_exit
                )
                signed_move = (
                    exit_price - position.entry
                    if position.instruction.side == "BUY"
                    else position.entry - exit_price
                )
                gross_r = signed_move / position.instruction.stop_distance
                spread_r = spread_price / position.instruction.stop_distance
                slippage_r = 2 * slippage_price / position.instruction.stop_distance
                completed.append(
                    {
                        "entry_time": position.entry_time,
                        "exit_time": bar.time,
                        "side": position.instruction.side,
                        "exit_reason": reason,
                        "gross_r": gross_r + spread_r + slippage_r,
                        "spread_r": spread_r,
                        "commission_r": commission_r,
                        "swap_r": 0.0,
                        "slippage_r": slippage_r,
                        "net_r": gross_r - commission_r,
                    }
                )
                position = None
        if position is None and pending is None and index < frame.index[-1]:
            candidate = decision(frame.loc[:index].copy())
            if candidate is not None:
                if (
                    candidate.side not in {"BUY", "SELL"}
                    or candidate.stop_distance <= 0
                    or candidate.take_distance <= 0
                ):
                    raise ValueError("invalid instruction")
                pending = candidate
    return pd.DataFrame(completed)
