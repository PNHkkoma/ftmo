import numpy as np
import pandas as pd
import pytest

from scripts import xau_demo_shadow
from scripts.xau_news_context import ScheduledRelease, load_surprises, news_context
from scripts.xau_price_context import M15, structure
from scripts.xau_research import decision_sides, paper_ledger
from scripts.xau_research_execution import HOLD, position_plan, simulate_bar_exit


def test_previous_session_and_pivot_become_visible_after_close():
    open_times = pd.date_range("2026-06-15T20:00:00Z", periods=10, freq=M15)
    bars = pd.DataFrame(
        {
            "time": open_times,
            "high": [101, 104, 110, 105, 106, 107, 111, 109, 109, 108],
            "low": [93, 94, 95, 93, 96, 95, 95, 96, 95, 96],
            "close": [99, 100, 102, 101, 104, 105, 109, 107, 108, 107],
        }
    )
    full = structure(bars)
    pd.testing.assert_frame_equal(full.iloc[:7], structure(bars.iloc[:7]))
    assert np.isnan(full.swing_high_distance.iloc[3])
    assert full.swing_high_distance.iloc[4] == -6
    assert full.previous_day_high_distance.iloc[4] == -6
    assert full.previous_day_high_distance.iloc[6] == -1


def test_scheduled_event_does_not_make_future_release_value_visible(tmp_path):
    journal = tmp_path / "journal.csv"
    journal.write_text(
        "scheduled_utc,received_utc,event_code,event_id,value_id,period,revision,forecast,actual\n"
        "2026-07-14T12:30:00Z,2026-07-14T12:00:00Z,consumer-price-index-mm,1,2,june,0,0.2,\n"
        "2026-07-14T12:30:00Z,2026-07-14T12:30:30Z,consumer-price-index-mm,1,2,june,0,0.1,0.5\n"
        "2026-07-14T12:30:00Z,2026-07-14T12:55:00Z,consumer-price-index-mm,1,2,june,1,0.1,0.8\n"
        "2026-07-14T12:30:00Z,2026-07-14T12:31:00Z,nonfarm-payrolls,3,4,june,0,150,200\n",
        encoding="utf-8",
    )
    shocks = load_surprises(journal)
    assert len(shocks) == 1
    assert shocks[0].value == pytest.approx(0.3)
    event = pd.Timestamp("2026-07-14T12:30:00Z")
    times = pd.DatetimeIndex([event - HOLD, event, event + M15, event + 5 * M15])
    features = news_context(times, [ScheduledRelease("CPI", event)], shocks)
    assert features.cpi_available.tolist() == [0, 0, 1, 0]
    assert features.calendar_block.tolist() == [True, True, True, False]


def test_bid_ask_gap_exits_beyond_stop_without_capping_loss():
    start = pd.Timestamp("2026-07-14T12:15:00Z")
    plan = position_plan(4000.0, 4000.4, -1, 6.0, 10.0)
    assert plan.lot == 0.01
    assert plan.planned_loss <= 9.0
    opens = pd.date_range(start, periods=5, freq=M15)
    prices = np.array([[4000, 4002, 3999], [4060, 4061, 4058], [4060, 4061, 4058],
                       [4060, 4061, 4058], [4060, 4061, 4058]], dtype=float)
    trade = simulate_bar_exit(opens, prices, np.full(5, 0.4), 0, plan)
    assert trade["reason"] == "SL_AT_OPEN"
    assert trade["exit_at"] == start + M15
    assert trade["exit"] == pytest.approx(4060.45)
    assert trade["net_usd"] < -plan.planned_loss


def test_signal_selection_includes_skip_and_excludes_overlapping_trades():
    start = pd.Timestamp("2026-07-14T12:15:00Z")
    times = pd.date_range(start, periods=5, freq=M15)
    choice = decision_sides(np.array([[0.1, -0.1], [0.1, 0.1], [-0.5, 0.3], [-0.2, -0.1], [-0.2, 0.1]]))
    outcomes = {at: {side: {"exit_at": at + M15}} for at, side in zip(times, choice, strict=True)}
    trades = paper_ledger(pd.Series(choice, index=times), outcomes)
    assert choice.tolist() == [1, 0, -1, 0, -1]
    assert [trade["at"] for trade in trades] == [times[0], times[-1]]


def test_demo_waits_for_received_bar_and_accepts_numpy_bool(monkeypatch):
    at = pd.Timestamp("2026-06-15T08:00:00Z")
    closes = at + pd.Timedelta(hours=9)
    quotes = pd.DataFrame(
        {
            "sample_at": [at + pd.Timedelta(seconds=1), at + pd.Timedelta(seconds=62)],
            "tick_at": [at + pd.Timedelta(seconds=1), at + pd.Timedelta(seconds=62)],
            "bid": [3500.0, 3500.05], "ask": [3500.4, 3500.45], "session_open": np.array([True, True]),
            "session_close_at": [closes, closes],
        }
    )
    bars = {"M15": pd.DataFrame({"ingested_at": [at + pd.Timedelta(seconds=10)]})}

    def received_rows(known, decisions, *, live_spreads):
        if known["M15"].empty:
            return pd.DataFrame()
        return pd.DataFrame(
            {"m15_atr14": [4.0], "spread_atr_ratio": [0.1], "pullback_side": [1]}, index=decisions,
        )

    monkeypatch.setattr(xau_demo_shadow, "feature_rows", received_rows)
    context = pd.DataFrame({"calendar_block": [False]}, index=pd.DatetimeIndex([at]))
    result = xau_demo_shadow.evaluate_decision(at, quotes, bars, context, {}, 10)
    assert result["status"] == "SCORED"
    assert result["sample_utc"] == quotes.sample_at.iloc[1]
    assert result["decisions"]["pullback_reference"]["plan"]["side"] == 1
