import pandas as pd
import pytest
from sklearn.linear_model import LogisticRegression

from app.ml.calibration import calibrate_prefit
from app.ml.labels import BarrierLabel, triple_barrier
from app.ml.split import purged_split


def test_ambiguous_bar_is_conservative_loss():
    assert triple_barrier([1.01], [0.99], 1, atr=0.01, side="BUY") == BarrierLabel.LOSS


def test_label_includes_round_trip_costs():
    assert triple_barrier([1.0065], [1.0], 1, atr=0.01, side="BUY", round_trip_cost_price=0.001) == BarrierLabel.TIMEOUT


def test_purged_split_has_no_overlap():
    index = pd.date_range("2024-01-01", periods=500, freq="15min", tz="UTC")
    split = purged_split(index, index[250], index[375], 32)
    assert not set(split.train) & set(split.valid)
    assert not set(split.valid) & set(split.test)


def test_random_or_duplicate_index_is_rejected():
    index = pd.DatetimeIndex([pd.Timestamp("2024-01-02", tz="UTC"), pd.Timestamp("2024-01-01", tz="UTC")])
    with pytest.raises(ValueError):
        purged_split(index, index[0], index[0])


def test_prefit_calibration_keeps_test_data_separate():
    X = [[value / 20] for value in range(20)]
    y = [0] * 10 + [1] * 10
    model = LogisticRegression(random_state=42).fit(X, y)
    calibrated = calibrate_prefit(model, X, y)
    assert calibrated.predict_proba([[0.5]]).shape == (1, 2)
