import json

import pandas as pd
import pytest

from app.ml.dataset import dataset_hash, normalize_export


def btc_export(tmp_path, *, latest_dst=False, many_dst=False):
    times = list(pd.date_range("2024-03-01", periods=400, freq="15min"))
    times += list(pd.date_range("2024-03-10 09:00", periods=4 if many_dst else 1, freq="15min"))
    if not latest_dst:
        times += [pd.Timestamp("2024-03-11 12:00")]
    if many_dst:
        times = times[-5:]
    frame = pd.DataFrame(dict(broker_time=times, open=60000, high=60100, low=59900, close=60050,
                             tick_volume=100, spread_points=100, point=.01, pip_size=1))
    csv = tmp_path / "BTCUSD_M15.csv"
    manifest = tmp_path / "BTCUSD_M15.manifest.json"
    frame.to_csv(csv, index=False)
    manifest.write_text(json.dumps(dict(symbol="BTCUSD", timeframe="M15", rows=len(frame),
        timestamp_semantics="broker_wall_time", broker_timezone="FTMO_NY_CLOSE", timezone_confirmed=True,
        exported_at_utc="2024-03-12T12:00:00Z", last_closed_broker_time=str(times[-1]))))
    return csv, manifest


def test_dst_quarantine_is_explicit_research_only_and_preserves_source(tmp_path):
    csv, manifest = btc_export(tmp_path)
    before = dataset_hash(csv)
    with pytest.raises(Exception, match="2024-03-10 02:00"):
        normalize_export(csv, manifest, "BTCUSD", "M15")
    frame, report = normalize_export(csv, manifest, "BTCUSD", "M15", quarantine_dst=True)
    assert len(frame) == 401 and report["source_rows"] == 402
    assert report["quarantined_dst_rows"] == 1
    assert report["quarantined_broker_times"] == ["2024-03-10T09:00:00"]
    assert report["timestamp_policy"] == "BTC_RESEARCH_DST_QUARANTINE"
    assert str(frame.time.iloc[-1]) == "2024-03-11 09:00:00+00:00"
    assert dataset_hash(csv) == before
    with pytest.raises(ValueError, match="BTC_RESEARCH_ONLY"):
        normalize_export(csv, manifest, "EURUSD", "M15", quarantine_dst=True)


@pytest.mark.parametrize("kwargs,reason", [({"latest_dst": True}, "LATEST_EXPORT_BAR_DST_UNRESOLVED"),
                                         ({"many_dst": True}, "EXCESSIVE_DST_QUARANTINE")])
def test_quarantine_does_not_hide_latest_or_excessive_bad_times(tmp_path, kwargs, reason):
    csv, manifest = btc_export(tmp_path, **kwargs)
    with pytest.raises(ValueError, match=reason):
        normalize_export(csv, manifest, "BTCUSD", "M15", quarantine_dst=True)


def test_quarantine_cannot_hide_invalid_source_rows(tmp_path):
    csv, manifest = btc_export(tmp_path)
    raw = json.loads(manifest.read_text())
    raw["rows"] -= 1
    manifest.write_text(json.dumps(raw))
    with pytest.raises(ValueError, match="EXPORT_ROW_COUNT_MISMATCH"):
        normalize_export(csv, manifest, "BTCUSD", "M15", quarantine_dst=True)
    raw["rows"] += 1
    manifest.write_text(json.dumps(raw))
    frame = pd.read_csv(csv)
    frame.loc[400, "low"] = 70000
    frame.to_csv(csv, index=False)
    with pytest.raises(ValueError, match="impossible OHLC"):
        normalize_export(csv, manifest, "BTCUSD", "M15", quarantine_dst=True)
