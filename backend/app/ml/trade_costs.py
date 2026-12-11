"""Transaction cost estimate using information available at entry."""

from math import isfinite


def estimate_entry_cost_r(
    *, entry_price: float | None, side: str, atr: float, tp_mult: float, sl_mult: float,
    fixed_cost_price: float, commission_rate_per_side: float,
) -> float:
    """Charge both notionals using the more expensive of the two planned exits.

    Actual fills, including gap exits, are accounted for by the outcome labeler.
    Fixed costs are the round-trip spread, slippage and any fixed commission.
    """
    if (
        side not in {"BUY", "SELL"}
        or not all(map(isfinite, (atr, tp_mult, sl_mult, fixed_cost_price, commission_rate_per_side)))
        or min(atr, tp_mult, sl_mult) <= 0
        or fixed_cost_price < 0
        or not 0 <= commission_rate_per_side <= 0.01
    ):
        raise ValueError("INVALID_MODEL_COST")
    notional_fee = 0.0
    if commission_rate_per_side:
        if entry_price is None or not isfinite(entry_price) or entry_price <= 0:
            raise ValueError("MODEL_ENTRY_PRICE_REQUIRED")
        higher_exit = entry_price + atr * (tp_mult if side == "BUY" else sl_mult)
        notional_fee = (entry_price + higher_exit) * commission_rate_per_side
    cost_r = (fixed_cost_price + notional_fee) / (atr * sl_mult)
    if not isfinite(cost_r):
        raise ValueError("INVALID_MODEL_COST")
    return cost_r
