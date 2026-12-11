import numpy as np
import pandas as pd
import pytest

from app.ml.split import purged_event_split

from scripts.train_models import _probability_metrics, selected_trade_metrics


def test_entry_selection_is_invariant_to_future_exit_fees():
    times = pd.date_range("2025-01-01", periods=2, freq="2h", tz="UTC")
    frame = pd.DataFrame({"timestamp": times, "exit_time": times + pd.Timedelta(minutes=15),
                          "gross_r": [1.0, 1.0], "cost_r": [0.1, 0.1],
                          "decision_cost_r": [0.1, 1.0]})
    p = np.full(len(frame), 0.7)
    for fee in (0.01, 1.0):
        frame["cost_r"] = fee
        frame["net_r"] = frame.gross_r - fee
        metrics = selected_trade_metrics(frame, p, p)
        assert metrics["selected_trades"] == 1
        assert metrics["first_entry_utc"] == times[0].isoformat()
        assert metrics["mean_net_r"] == pytest.approx(1 - fee)


@pytest.mark.parametrize("column,offset", [
    ("label_end", None), ("exit_time", None), ("exit_time", -1), ("exit_time", 3)
])
def test_label_and_exit_timestamps_cannot_escape_the_purging_horizon(column, offset):
    times = pd.date_range("2025-01-01", periods=20, freq="h", tz="UTC")
    data = pd.DataFrame({"timestamp": times, "exit_time": times + pd.Timedelta(minutes=15),
                         "label_end": times + pd.Timedelta(hours=1)})
    data.loc[18, column] = pd.NaT if offset is None else times[18] + pd.Timedelta(hours=offset)
    with pytest.raises(ValueError, match="horizon"):
        purged_event_split(data)


def test_probability_skill_compares_to_pre_holdout_base_rate():
    y = [0, 0, 0, 1]
    baseline = 0.75
    assert _probability_metrics(y, np.full(4, baseline), baseline)["brier_skill_vs_prior"] == pytest.approx(0)
    assert _probability_metrics(y, np.array(y, dtype=float), baseline)["brier_skill_vs_prior"] == pytest.approx(1)
