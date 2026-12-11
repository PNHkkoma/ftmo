import pandas as pd
import pytest

from backtest.event_driven import Instruction, run_events


def bars() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "time": pd.date_range("2026-01-01", periods=4, freq="15min", tz="UTC"),
            "open": [1.0] * 4,
            "high": [1.001, 1.02, 1.001, 1.001],
            "low": [0.999, 0.98, 0.999, 0.999],
            "close": [1.0] * 4,
        }
    )


def test_event_engine_never_passes_future_bars_and_enters_next_open():
    seen: list[int] = []

    def decide(history):
        seen.append(len(history))
        return Instruction("BUY", 0.01, 0.01) if len(history) == 1 else None

    trades = run_events(bars(), decide, spread_price=0)
    assert seen[0] == 1
    assert trades.iloc[0].entry_time == bars().iloc[1].time


def test_event_engine_resolves_ambiguous_bar_as_stop():
    trades = run_events(
        bars(),
        lambda history: Instruction("BUY", 0.01, 0.01) if len(history) == 1 else None,
        spread_price=0,
    )
    assert trades.iloc[0].exit_reason == "SL"
    assert trades.iloc[0].net_r == pytest.approx(-1)
