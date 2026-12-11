"""Closed-M15 continuation after one opposite close fully reverses."""
from app.domain.enums import Decision
from app.domain.instruments import get_instrument
from app.ml.trade_costs import estimate_entry_cost_r


def confirmed_pullback(side: Decision, values: dict[str, float]) -> bool:
    """The caller supplies a valid H4/H1/M15 setup before this trigger."""
    if side not in (Decision.BUY, Decision.SELL):
        return False
    sign = 1 if side == Decision.BUY else -1
    latest = sign * values["m15_return_1"]
    two_bars = sign * values["m15_return_2"]
    # Both returns end at the same positive close. Their order tells us the
    # direction of the preceding bar, without consulting the following open.
    return latest > 0 and 0 <= two_bars < latest


def cost_assumptions(symbol: str) -> tuple[float, float]:
    """Fixed round-trip slippage in pips and per-side notional commission reserve."""
    return {
        "BTCUSD": (5.0, 0.0004),
        "XAUUSD": (1.0, 0.00005),
        "EURUSD": (0.1, 0.0),
        "USDJPY": (0.1, 0.0),
    }[symbol]


def pullback_cost_r(symbol: str, side: Decision, values: dict[str, float],
                    entry_price: float, tp_mult: float, sl_mult: float) -> float:
    slippage, commission = cost_assumptions(symbol)
    return estimate_entry_cost_r(
        entry_price=entry_price, side=side.value, atr=values["m15_atr14"],
        tp_mult=tp_mult, sl_mult=sl_mult, commission_rate_per_side=commission,
        fixed_cost_price=(values["spread_pips"] + slippage) * get_instrument(symbol).pip_size,
    )
