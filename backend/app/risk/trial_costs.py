"""Minimum cost reserves for the demo rule trials, in quote currency per unit."""

from app.domain.enums import Decision
from app.ml.trade_costs import estimate_entry_cost_r

# Minimum per-side rates enforced by RuleTrialCostsReady in FtmoBridgeEA.
# FX reserves are applied during lot sizing; only the quoted spread is known here.
MINIMUM_RATE_PER_SIDE = {"BTCUSD": 0.0004, "XAUUSD": 0.00005}


def trial_cost_reserve_r(market, direction: Decision, stop: float, take: float) -> float:
    return estimate_entry_cost_r(
        entry_price=market.ask if direction == Decision.BUY else market.bid,
        side=direction.value,
        atr=stop,
        sl_mult=1.0,
        tp_mult=take / stop,
        fixed_cost_price=market.ask - market.bid,
        commission_rate_per_side=MINIMUM_RATE_PER_SIDE.get(market.symbol, 0.0),
    )
