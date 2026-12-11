"""Explicit research pip conventions, never inferred from forex-only constants.

These are conservative initial spread caps, not broker contract specifications.
The terminal must use SymbolInfo/OrderCalcProfit for actual order sizing.
"""

from dataclasses import dataclass
from types import MappingProxyType


@dataclass(frozen=True)
class Instrument:
    symbol: str
    pip_size: float
    max_spread_pips: float
    news_currencies: frozenset[str]


INSTRUMENTS = MappingProxyType(
    {
        "EURUSD": Instrument("EURUSD", 0.0001, 1.5, frozenset({"EUR", "USD"})),
        "USDJPY": Instrument("USDJPY", 0.01, 2.0, frozenset({"USD", "JPY"})),
        "XAUUSD": Instrument("XAUUSD", 0.1, 5.0, frozenset({"USD"})),
        "BTCUSD": Instrument("BTCUSD", 1.0, 50.0, frozenset({"USD"})),  # research unit = $1, not broker tick
    }
)


def get_instrument(symbol: str) -> Instrument:
    try:
        return INSTRUMENTS[symbol.strip().upper()]
    except KeyError as exc:
        raise ValueError("INVALID_SYMBOL") from exc
