import pandas as pd

from backtest.ftmo_simulator import simulate_limits


def test_ftmo_simulator_is_chronological_and_enforces_internal_total_lock():
    trades = pd.DataFrame(
        {
            "exit_time": pd.date_range("2026-01-05", periods=20, freq="D", tz="UTC"),
            "net_r": [-1.0] * 20,
        }
    )
    result = simulate_limits(trades)
    assert result.executed_trades < result.attempted_trades
    assert result.internal_lock_count > 0
    assert result.ftmo_breach_count == 0


def test_ftmo_simulator_uses_prague_day_boundaries():
    trades = pd.DataFrame(
        {
            "exit_time": ["2026-07-01T21:30:00Z", "2026-07-01T22:30:00Z"],
            "net_r": [-2.0, -2.0],
        }
    )
    result = simulate_limits(trades)
    assert result.executed_trades == 2
