from datetime import datetime, time, timezone
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

from app.ml import inference
from app.ml.features import WINDOWS, FeatureVector
from app.ml.labels import physical_barrier_outcome
from app.ml.trade_costs import estimate_entry_cost_r


class Classifier:
    def predict_proba(self, frame):
        return np.array([[0.25, 0.75]])


@pytest.fixture
def btc_model(monkeypatch):
    artifact = SimpleNamespace(
        model_id="btc-test", model_hash="test", path=Path("test"), runtime_versions={},
        created_at=datetime.now(timezone.utc), threshold=0.80,
    )
    selection = {
        "entry_start_utc": "06:00", "entry_end_utc": "17:00", "friday_entry_cutoff_utc": "14:00",
        "max_spread_atr_ratio": 0.12, "max_spread_pips": 50,
    }
    bundle = {
        "symbol": "BTCUSD", "features": ["m15_atr14", "side_buy"], "model": Classifier(),
        "challenger": Classifier(), "label_parameters": {"tp_mult": 0.60, "sl_mult": 0.45, "max_bars": 32},
        "commission_rate_per_side": 0.0004, "slippage_pips": 1, "candidate_selection": selection,
    }
    settings = SimpleNamespace(
        symbol="BTCUSD", model_registry_path=Path("."), max_model_age_days=30, label_tp_atr_mult=0.60,
        label_sl_atr_mult=0.45, label_max_bars=32, entry_start_utc=time(6), entry_end_utc=time(17),
        friday_entry_cutoff_utc=time(14), max_spread_atr_ratio=0.12, min_model_pwin=0.62,
        max_model_disagreement=0.12, min_expected_value_r=0.08,
    )
    vector = FeatureVector(
        "test", artifact.created_at, {"m15_atr14": 100, "spread_pips": 2, "spread_atr_ratio": 0.02}, WINDOWS,
    )
    monkeypatch.setattr(inference, "load_champion", lambda *args, **kwargs: artifact)
    monkeypatch.setattr(inference, "validate_runtime_versions", lambda versions: None)
    monkeypatch.setattr(inference, "_load_bundle", lambda *args: bundle)
    return artifact, settings, vector, bundle


def test_notional_commission_changes_the_live_decision(btc_model):
    artifact, settings, vector, bundle = btc_model
    artifact.threshold = 0.62
    costly = inference.score(vector, settings, side="BUY", entry_price=80000)
    assert costly.expected_value_r == pytest.approx(0.75 - (3 + 160060 * 0.0004) / 45)
    assert not inference.accepts(costly, settings)
    bundle["commission_rate_per_side"] = 0
    free_of_notional_fee = inference.score(vector, settings, side="BUY", entry_price=80000)
    assert inference.accepts(free_of_notional_fee, settings)


def test_live_respects_champion_and_operator_thresholds(btc_model):
    artifact, settings, vector, bundle = btc_model
    bundle["commission_rate_per_side"] = 0
    prediction = inference.score(vector, settings, side="SELL", entry_price=80000)
    assert prediction.expected_value_r > settings.min_expected_value_r
    assert not inference.accepts(prediction, settings)
    artifact.threshold = 0.70
    prediction = inference.score(vector, settings, side="SELL", entry_price=80000)
    assert inference.accepts(prediction, settings)
    settings.min_model_pwin = 0.76
    assert not inference.accepts(prediction, settings)


def test_btc_does_not_assume_missing_fees_or_reference_price_are_zero(btc_model):
    _, settings, vector, bundle = btc_model
    with pytest.raises(ValueError, match="MODEL_ENTRY_PRICE_REQUIRED"):
        inference.score(vector, settings, side="BUY")
    del bundle["commission_rate_per_side"]
    with pytest.raises(ValueError, match="MODEL_COMMISSION_RATE_MISSING"):
        inference.score(vector, settings, side="BUY", entry_price=80000)


@pytest.mark.parametrize("side", ["BUY", "SELL"])
def test_projected_fee_covers_both_planned_exits(side):
    estimate = estimate_entry_cost_r(entry_price=80000, side=side, atr=100, tp_mult=0.60, sl_mult=0.45,
                                     fixed_cost_price=3, commission_rate_per_side=0.0004)
    actual_costs = [
        physical_barrier_outcome([80000], [high], [low], [80000], 80000, 100, side, max_bars=1,
                                 round_trip_cost_price=3, commission_rate_per_side=0.0004).cost_r
        for high, low in ((80060, 80000), (80000, 79940))
    ]
    assert estimate == pytest.approx(max(actual_costs))
