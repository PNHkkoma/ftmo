"""Synthetic fixtures validate plumbing only; they are never deployed as models."""

import importlib.util
import json
import sys
from argparse import Namespace
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from app.domain.schemas import Bar
from app.ml.dataset import load_bars, normalize_export
from app.ml.features import MODEL_FEATURE_NAMES, PRICE_COLUMNS, build_feature_batch, build_features
from app.ml.labels import BarrierLabel, physical_barrier_outcome
from app.ml.registry import evidence_readiness, load_champion, sha256
from app.ml.split import purged_event_split

PROJECT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT / "scripts"))


def script(name):
    spec = importlib.util.spec_from_file_location(name, PROJECT / "scripts" / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def history(count, minutes, decision, scale=1):
    phase = np.arange(count)
    center = scale * (1.08 + phase * 0.00001 + np.sin(phase / 7) * 0.0002)
    return [
        Bar(
            time=decision - timedelta(minutes=minutes * (count - i)),
            open=float(value),
            high=float(value + scale * 0.0005),
            low=float(value - scale * 0.0005),
            close=float(value + scale * 0.0001),
            tick_volume=100 + int(i % 7),
        )
        for i, value in enumerate(center)
    ]


def test_batch_and_online_features_are_identical_for_all_instrument_scales():
    decision = datetime(2026, 9, 3, 12, tzinfo=timezone.utc)
    for pip_size, scale in ((0.0001, 1), (0.01, 100), (0.1, 2000)):
        bars = [history(count, minutes, decision, scale) for count, minutes in ((500, 15), (300, 60), (300, 240))]
        online = build_features(*bars, decision, 1.0, pip_size)
        arrays = [
            pd.DataFrame([bar.model_dump() for bar in values])[PRICE_COLUMNS].to_numpy(dtype=float) for values in bars
        ]
        batch = build_feature_batch(
            *[np.stack([array, array]) for array in arrays],
            pd.DatetimeIndex([decision, decision]),
            np.array([1.0, 1.0]),
            pip_size,
        )
        np.testing.assert_allclose(list(online.values.values()), batch.iloc[0].to_numpy(), rtol=1e-13)
        np.testing.assert_allclose(batch.iloc[0], batch.iloc[1], rtol=1e-13)
        assert set(online.values) | {"side_buy"} == set(MODEL_FEATURE_NAMES)
        assert online.values["spread_atr_ratio"] == pytest.approx(pip_size / online.values["m15_atr14"])


def test_old_prefix_does_not_change_canonical_feature_window():
    decision = datetime(2026, 9, 3, 12, tzinfo=timezone.utc)
    full = [history(count, minutes, decision) for count, minutes in ((700, 15), (500, 60), (500, 240))]
    truncated = [values[-count:] for values, count in zip(full, (500, 300, 300), strict=True)]
    assert build_features(*full, decision, 1).values == build_features(*truncated, decision, 1).values


def test_stale_bars_fail_even_with_fresh_decision_time():
    decision = datetime(2026, 9, 3, 12, tzinfo=timezone.utc)
    old = decision - timedelta(days=7)
    with pytest.raises(ValueError, match="STALE_M15"):
        build_features(history(500, 15, old), history(300, 60, old), history(300, 240, old), decision, 1)


def test_physical_barrier_cost_does_not_move_stop_or_target():
    result = physical_barrier_outcome(
        [1], [1.007], [0.999], [1.003], 1, 0.01, "BUY", max_bars=1, round_trip_cost_price=0.001
    )
    assert result.label == BarrierLabel.WIN
    assert result.exit_price == pytest.approx(1.006)
    assert result.net_r == pytest.approx((0.006 - 0.001) / 0.0045)


def test_same_bar_loss_and_adverse_gap_are_conservative():
    ambiguous = physical_barrier_outcome([1], [1.02], [0.98], [1], 1, 0.01, "BUY", max_bars=1)
    gap = physical_barrier_outcome([0.98], [0.99], [0.97], [0.985], 1, 0.01, "BUY", max_bars=1)
    assert ambiguous.label == BarrierLabel.LOSS
    assert ambiguous.gross_r == pytest.approx(-1)
    assert gap.gross_r < -1


def test_partial_label_horizon_rejected():
    with pytest.raises(ValueError, match="INVALID_BARRIER"):
        physical_barrier_outcome([1], [1.1], [0.9], [1], 1, 0.01, "BUY", max_bars=32)


def test_btc_notional_fees_charge_entry_and_actual_exit_without_moving_barriers():
    outcome = physical_barrier_outcome([80000], [80065], [79999], [80050], 80000, 100, "BUY", max_bars=1,
                                       round_trip_cost_price=6, commission_rate_per_side=.0004)
    assert outcome.exit_price == 80060
    assert outcome.cost_r == pytest.approx((6 + (80000 + 80060) * .0004) / 45)
    assert outcome.label == BarrierLabel.LOSS and outcome.net_r < 0
    with pytest.raises(ValueError, match="INVALID_BARRIER"):
        physical_barrier_outcome([1], [1.1], [.9], [1], 1, .01, "BUY", max_bars=1,
                                 commission_rate_per_side=-.001)


def export_fixture(tmp_path, wall_times, zone="FTMO_NY_CLOSE", confirmed=True):
    csv = tmp_path / "EURUSD_M15.csv"
    frame = pd.DataFrame(
        {
            "broker_time": wall_times,
            "open": 1.1,
            "high": 1.101,
            "low": 1.099,
            "close": 1.1005,
            "tick_volume": 100,
            "spread_points": 10,
            "point": 0.00001,
            "pip_size": 0.0001,
        }
    )
    frame.to_csv(csv, index=False)
    manifest = tmp_path / "EURUSD_M15.manifest.json"
    manifest.write_text(
        json.dumps(
            {
                "symbol": "EURUSD",
                "timeframe": "M15",
                "rows": len(frame),
                "timestamp_semantics": "broker_wall_time",
                "broker_timezone": zone,
                "timezone_confirmed": confirmed,
                "exported_at_utc": "2026-09-05T12:00:00Z",
                "last_closed_broker_time": wall_times[-1],
            }
        ),
        encoding="utf-8",
    )
    return csv, manifest


def test_raw_broker_time_is_never_assumed_utc(tmp_path):
    csv, manifest = export_fixture(tmp_path, ["2026.09.03 12:00:00"], confirmed=False)
    with pytest.raises(ValueError, match="BROKER_TIMEZONE_UNCONFIRMED"):
        normalize_export(csv, manifest, "EURUSD", "M15")


def test_ftmo_new_york_dst_not_european_dst(tmp_path):
    csv, manifest = export_fixture(tmp_path, ["2023.10.30 12:00:00", "2023.11.06 12:00:00"])
    frame, report = normalize_export(csv, manifest, "EURUSD", "M15")
    assert frame.time.dt.hour.tolist() == [9, 10]
    assert report["timezone_confirmed"] is True
    assert frame.spread_pips.tolist() == pytest.approx([1, 1])


def test_export_manifest_must_match_latest_bar(tmp_path):
    csv, manifest = export_fixture(tmp_path, ["2026.09.03 12:00:00"])
    metadata = json.loads(manifest.read_text())
    metadata["last_closed_broker_time"] = "2026.09.03 11:45:00"
    manifest.write_text(json.dumps(metadata))
    with pytest.raises(ValueError, match="EXPORT_LAST_CLOSED_TIME_MISMATCH"):
        normalize_export(csv, manifest, "EURUSD", "M15")


def test_normalized_csv_rejects_naive_timestamps(tmp_path):
    csv = tmp_path / "bars.csv"
    pd.DataFrame(
        {"time": ["2026-09-03 12:00:00"], "open": 1, "high": 2, "low": 0.5, "close": 1.1, "tick_volume": 1}
    ).to_csv(csv, index=False)
    with pytest.raises(ValueError, match="AMBIGUOUS_TIMEZONE"):
        load_bars(csv)


def test_temporal_purge_uses_full_label_time_not_candidate_count():
    times = pd.date_range("2026-01-01", periods=1000, freq="15min", tz="UTC")
    data = pd.DataFrame({"timestamp": times, "label_end": times + pd.Timedelta(hours=8)})
    train, calibration, test = purged_event_split(data)
    assert train.label_end.max() < calibration.timestamp.min()
    assert calibration.label_end.max() < test.timestamp.min()
    assert len(train) == 568
    assert len(calibration) == 168
    assert len(test) == 200


def test_missing_exports_produce_honest_waiting_status_without_models(tmp_path):
    worker = script("auto_train")
    args = Namespace(
        input_dir=tmp_path / "inbox",
        symbols=["XAUUSD", "USDJPY", "EURUSD"],
        data_dir=tmp_path / "processed",
        models_root=tmp_path / "models",
        threads=2,
        status_path=tmp_path / "reports" / "status.json",
        cost_config=None,
    )
    result = worker.run_cycle(args)
    assert result["auto_promotion"] is False
    assert all(value["state"] == "WAITING_FOR_MT5_EXPORT" for value in result["symbols"].values())
    assert not args.models_root.exists()


def test_registry_never_reuses_another_symbols_champion(tmp_path):
    (tmp_path / "registry.json").write_text('{"champion":"legacy"}')
    with pytest.raises(FileNotFoundError):
        load_champion(tmp_path, symbol="USDJPY")


def test_claimed_readiness_requires_hash_bound_independent_evidence(tmp_path):
    from app.ml import FEATURE_SCHEMA_VERSION

    champion = tmp_path / "EURUSD" / "champion"
    champion.mkdir(parents=True)
    artifact = champion / "bundle.joblib"
    artifact.write_bytes(b"not deserialized by readiness check")
    digest = sha256(artifact)
    eligibility = {"eligible_for_demo": True, "blockers": []}
    report = champion / "evaluation.json"
    report.write_text(
        json.dumps({"model_id": "test", "symbol": "EURUSD", "model_hash": digest, "eligibility": eligibility}),
        encoding="utf-8",
    )
    (champion / "metadata.json").write_text(
        json.dumps(
            {
                "model_id": "test",
                "symbol": "EURUSD",
                "model_type": "test",
                "artifact": "bundle.joblib",
                "threshold": 0.62,
                "model_hash": digest,
                "feature_schema_version": FEATURE_SCHEMA_VERSION,
                "created_at": datetime.now(timezone.utc).isoformat(),
                "eligibility": eligibility,
                "evaluation_report": "evaluation.json",
                "evaluation_hash": sha256(report),
            }
        ),
        encoding="utf-8",
    )
    (champion.parent / "registry.json").write_text('{"champion":"test"}')
    reasons = evidence_readiness(tmp_path, "EURUSD")
    assert "WALK_FORWARD_EVIDENCE_MISSING" in reasons
    assert "SHADOW_FORWARD_EVIDENCE_MISSING" in reasons


def test_training_outcome_fields_cannot_enter_model_features():
    assert not {"label", "label_end", "exit_time", "gross_r", "net_r", "cost_r", "bars_held"} & set(MODEL_FEATURE_NAMES)
    assert "side_buy" in MODEL_FEATURE_NAMES


def test_thread_budget_is_bounded():
    train = script("train_models")
    with pytest.raises(ValueError, match="between 1 and 12"):
        train.bounded_threads(64)


def test_btc_research_includes_weekends_without_relaxing_forex_sessions():
    builder = script("build_dataset")
    for value in ("2026-09-06T01:00:00Z", "2026-09-04T19:00:00Z", "2026-09-03T02:00:00Z"):
        stamp = pd.Timestamp(value)
        assert builder.research_session_allowed(stamp, "BTCUSD")
        assert not builder.research_session_allowed(stamp, "EURUSD")
    assert builder.research_session_allowed(pd.Timestamp("2026-09-03T08:00:00Z"), "EURUSD")


def test_rule_reference_does_not_use_model_probability_or_double_count_positions():
    train = script("train_models")
    times = pd.date_range("2026-09-01", periods=4, freq="30min", tz="UTC")
    data = pd.DataFrame({"timestamp": times, "exit_time": times + pd.Timedelta(minutes=45),
                         "cost_r": [.1] * 4, "gross_r": [1.333, -1, -1, 1.333]})
    data["net_r"] = data.gross_r - data.cost_r
    zeros = np.zeros(4)
    assert train.selected_trade_metrics(data, zeros, zeros)["selected_trades"] == 0
    result = train.selected_trade_metrics(data, zeros, zeros, rule_only=True)
    assert result["selected_trades"] == 2 and result["net_win_rate"] == .5


def test_actual_lightgbm_xgboost_fit_stays_research_only(tmp_path):
    """Fit real libraries on explicitly synthetic test-only data, never promote."""
    train = script("train_models")
    rng = np.random.default_rng(42)
    rows = 1000
    features = pd.DataFrame(rng.normal(size=(rows, len(MODEL_FEATURE_NAMES))), columns=MODEL_FEATURE_NAMES)
    features["side_buy"] = np.arange(rows) % 2
    labels = np.where(rng.uniform(size=rows) > 0.5, "WIN", "LOSS")
    timestamps = pd.date_range("2025-01-01", periods=rows, freq="h", tz="UTC")
    features["timestamp"] = timestamps
    features["label_end"] = timestamps + pd.Timedelta(hours=8)
    features["exit_time"] = timestamps + pd.Timedelta(hours=1)
    features["symbol"] = "EURUSD"
    features["side"] = np.where(features.side_buy == 1, "BUY", "SELL")
    features["label"] = labels
    features["gross_r"] = np.where(labels == "WIN", 0.60 / 0.45, -1)
    features["cost_r"] = 0.10
    features["net_r"] = features.gross_r - features.cost_r
    dataset = tmp_path / "SYNTHETIC_TEST_ONLY.parquet"
    features.to_parquet(dataset, index=False)
    result = train.train_candidate(dataset, "synthetic-test-only", "EURUSD", tmp_path / "models", threads=1)
    assert result["eligibility"]["eligible_for_demo"] is False
    assert "WALK_FORWARD_NOT_COMPLETED" in result["eligibility"]["blockers"]
    assert result["metrics"]["holdout_rows"] == 200
    assert result["metrics"]["purged_rows"] == 16
    assert (Path(result["candidate_path"]) / "evaluation.json").exists()
    assert not (tmp_path / "models" / "EURUSD" / "registry.json").exists()


def test_dataset_batch_preserves_live_values_and_next_bar_label_horizon(monkeypatch):
    from app.domain.enums import Decision

    builder = script("build_dataset")
    monkeypatch.setattr(builder, "setup_direction", lambda *_: Decision.BUY)
    monkeypatch.setattr(builder, "entry_aligned", lambda *_: True)
    decision = datetime(2026, 9, 3, 17, tzinfo=timezone.utc)
    series = [history(count, minutes, decision) for count, minutes in ((700, 15), (400, 60), (400, 240))]
    frames = [pd.DataFrame([bar.model_dump() for bar in values]) for values in series]
    result = builder.build_candidate_dataset(*frames, "EURUSD", spread_pips=0.8, batch_size=64)
    row = result.iloc[0]
    timestamp = row.timestamp.to_pydatetime()
    closed = [
        [bar for bar in values if bar.time + timedelta(minutes=minutes) <= timestamp]
        for values, minutes in zip(series, (15, 60, 240), strict=True)
    ]
    online = build_features(*closed, timestamp, 0.8)
    for name, value in online.values.items():
        assert row[name] == pytest.approx(value, abs=1e-13)
    assert row.label_end.value - row.timestamp.value == 8 * 60 * 60 * 1_000_000_000
    assert row.exit_time > row.timestamp
    assert row.net_r == pytest.approx(row.gross_r - row.cost_r)


def test_explicit_utc_bar_close_preserves_nanoseconds_and_offset():
    builder = script("build_dataset")
    broker_offset = pd.Timestamp("2026-09-03T17:00:00.123456789+03:00")
    result = builder._add_utc_minutes(broker_offset, 15)
    assert result.isoformat() == "2026-09-03T14:15:00.123456789+00:00"
    assert result.value - broker_offset.value == 15 * 60 * 1_000_000_000


def test_explicit_bar_close_rejects_naive_timestamp():
    builder = script("build_dataset")
    with pytest.raises(ValueError, match="aware UTC timestamp required"):
        builder._add_utc_minutes(pd.Timestamp("2026-09-03T17:00:00"), 15)
