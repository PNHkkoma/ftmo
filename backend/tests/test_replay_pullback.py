import importlib
import json
from types import SimpleNamespace

import pandas as pd
import pytest

from app.domain.enums import Decision
from app.ml.dataset import dataset_hash
from app.ml.split import purged_event_split
from app.strategy.pullback import confirmed_pullback, pullback_cost_r
from scripts.replay_pullback import SYMBOLS, metrics, report_for, select


@pytest.mark.parametrize(("side", "latest", "two_bars", "expected"), [
    ("BUY", .02, .01, True), ("SELL", -.02, -.01, True),
    ("BUY", .02, .02, False), ("BUY", .02, -.01, False),
    ("BUY", -.02, -.04, False), ("SELL", -.02, .01, False), ("SKIP", .02, .01, False),
])
def test_reclaim_uses_only_the_two_closed_returns(side, latest, two_bars, expected):
    features = {"m15_return_1": latest, "m15_return_2": two_bars}
    assert confirmed_pullback(Decision(side), features) is expected


def event(symbol, timestamp, *, hours_held=1, net=1, pullback=True):
    t = pd.Timestamp(timestamp, tz="UTC")
    return {"symbol": symbol, "timestamp": t, "exit_time": t + pd.Timedelta(hours=hours_held),
            "label_end": t + pd.Timedelta(hours=8), "net_r": net, "cost_r": .2,
            "cost_ok": True, "pullback": pullback, "label": "WIN" if net > 0 else "LOSS"}


def test_account_caps_ties_overlap_and_boundary_horizon():
    samples = [event("XAUUSD", "2025-01-07 07:00"), event("BTCUSD", "2025-01-07 07:00", hours_held=2),
               event("EURUSD", "2025-01-07 08:00"), event("EURUSD", "2025-01-07 09:00"),
               event("USDJPY", "2025-01-07 11:00"), event("EURUSD", "2025-01-08 01:00", pullback=False),
               event("BTCUSD", "2025-01-08 23:00")]
    rows = pd.DataFrame(samples)
    start, end = pd.Timestamp("2025-01-07", tz="UTC"), pd.Timestamp("2025-01-09", tz="UTC")
    selected, raw = select(rows, start, end, True)
    assert raw == 5
    assert [(r.symbol, r.timestamp.hour) for r in selected] == [("BTCUSD", 7), ("EURUSD", 9)]
    baseline, _ = select(rows, start, end, False)
    assert len(baseline) == 3


def test_inactive_weeks_and_closed_loss_cooldown():
    start, end = pd.Timestamp("2025-01-05 23:00", tz="UTC"), pd.Timestamp("2025-02-02 23:00", tz="UTC")
    rows = pd.DataFrame([event("EURUSD", f"2025-01-{day:02} {hour:02}:00", net=net)
                         for day, hour, net in [(6, 6, -1), (6, 9, -1), (7, 6, -1), (7, 9, -1),
                                               (8, 10, 1), (9, 10, 1)]])
    result = metrics(rows, start, end, True)
    assert result["selected_trades"] == 5
    assert result["full_weeks"] == 4 and result["zero_weeks"] == 3
    assert result["trades_per_week"] == 1.25 and result["longest_gap_days"] > 24
    assert result["mean_net_r"] == -.6 and result["stress_2_mean_net_r"] == -.8
    rows["pullback"] = False
    result = metrics(rows, start, end, True)
    assert result["zero_weeks"] == 4 and result["longest_gap_days"] == 28
    assert result["net_win_rate"] is None


def test_quick_profitable_targets_use_all_entries_and_closed_m15_bars():
    outcomes = [(15, "WIN", .9), (30, "WIN", .8), (45, "WIN", .7),
                (15, "TIMEOUT", .2), (15, "WIN", -.1), (15, "LOSS", -1.1)]
    samples = []
    for day, (minutes, label, net) in enumerate(outcomes, start=6):
        sample = event("EURUSD", f"2025-01-{day:02} 06:00", hours_held=minutes / 60, net=net)
        samples.append({**sample, "label": label})
    rows = pd.DataFrame(samples)
    start, end = pd.Timestamp("2025-01-06", tz="UTC"), pd.Timestamp("2025-01-15", tz="UTC")
    result = metrics(rows, start, end, True)
    assert result["selected_trades"] == 6
    assert (result["tp_within_15m_count"], result["tp_within_30m_count"]) == (1, 2)
    assert result["tp_within_15m_rate"] == pytest.approx(1 / 6, abs=.00001)
    assert result["tp_within_30m_rate"] == pytest.approx(2 / 6, abs=.00001)
    assert result["median_profitable_tp_bar_close_minutes"] == 30
    rows["pullback"] = False
    empty = metrics(rows, start, end, True)
    assert empty["tp_within_15m_count"] == empty["tp_within_30m_count"] == 0
    assert empty["tp_within_15m_rate"] is empty["tp_within_30m_rate"] is None
    assert empty["median_profitable_tp_bar_close_minutes"] is None


def test_snapshot_identity_common_interval_and_causal_costs(tmp_path):
    status = {"completed_at_utc": "2025-07-01T00:00:00Z", "symbols": {}}
    starts, ends = [], []
    for n, symbol in enumerate(SYMBOLS):
        times = pd.date_range("2024-04-02 06:00", periods=38, freq="7D", tz="UTC") + pd.Timedelta(days=n)
        data = pd.DataFrame({"timestamp": times, "exit_time": times + pd.Timedelta(hours=1),
                             "label_end": times + pd.Timedelta(hours=8), "side": "BUY", "symbol": symbol,
                             "spread_pips": .5, "m15_atr14": 100., "m15_return_1": .01,
                             "m15_return_2": .005, "gross_r": 1., "label": "WIN"})
        snap_id = f"test-{n}"
        snap = tmp_path / "data" / "processed" / symbol / "snapshots" / snap_id
        snap.mkdir(parents=True)
        data.to_parquet(snap / "candidates.parquet", index=False)
        through = times[-1] + pd.Timedelta(weeks=2)
        bt = times.union(times - pd.Timedelta(minutes=15)).union(pd.DatetimeIndex([through]))
        bars = pd.DataFrame({"time": bt, "open": 1000., "close": 1000., "spread_pips": .5})
        bars.to_parquet(snap / "M15.parquet", index=False)
        _, _, test = purged_event_split(data)
        meta = {"dataset_hash": dataset_hash(snap / "candidates.parquet"), "model_id": snap_id, "symbol": symbol,
                "label_parameters": {"tp_mult": .60, "sl_mult": .45},
                "metrics": {"test_start": test.timestamp.min().isoformat(), "holdout_rows": len(test),
                            "selected_strategy": {"selected_trades": 0}}}
        mp = tmp_path / "models" / symbol / "challengers" / snap_id / "metadata.json"
        mp.parent.mkdir(parents=True)
        mp.write_text(json.dumps(meta))
        status["symbols"][symbol] = {"model_id": snap_id}
        starts.append(test.timestamp.min())
        ends.append(through + pd.Timedelta(minutes=15))
    sp = tmp_path / "reports" / "auto_train" / "status.json"
    sp.parent.mkdir(parents=True)
    sp.write_text(json.dumps(status))
    report = report_for(tmp_path)
    result = report["dashboard"]
    assert pd.Timestamp(result["start_utc"]) == max(starts)
    assert pd.Timestamp(result["end_utc"]) == min(ends)
    assert result["longest_gap_days"] == pytest.approx(11 + 15 / (24 * 60), abs=.001)
    assert result["selected_trades"] == result["comparison"]["baseline"]["selected_trades"]
    assert result["mean_net_r"] < 1
    assert pullback_cost_r("XAUUSD", Decision.BUY, {"m15_atr14": 100., "spread_pips": .5}, 1000., .6, .45) > 0
    for symbol in SYMBOLS:
        results = report["symbols"][symbol]
        assert results["common_window_spreads"]["positive_within_cap_fraction"] == 1.0
        assert len(results["calibration_forward_blocks"]) == 3
        assert results["calibration_forward_blocks"][-1]["end_utc"] == results["holdout_pullback"]["start_utc"]
    mp.write_text(json.dumps({**meta, "dataset_hash": "wrong"}))
    with pytest.raises(ValueError, match="identity/hash"):
        report_for(tmp_path)


def test_trainer_refresh_honors_paths_and_retains_previous_report(tmp_path, monkeypatch):
    from scripts import auto_train

    worker = importlib.import_module("replay_pullback")

    target = tmp_path / "arbitrary" / "report.json"
    args = SimpleNamespace(data_dir=tmp_path / "snapshots", models_root=tmp_path / "models",
                           status_path=tmp_path / "training" / "status.json", pullback_report=target)
    status = {"completed_at_utc": "2026-11-19T00:00:00Z", "symbols": {
        s: {"model_id": s, "state": "UNCHANGED_REAL_HISTORY"} for s in SYMBOLS}}
    observed = {}
    def valid(root, **options):
        observed.update(options)
        return {"dashboard": {"selected_trades": 2}}
    monkeypatch.setattr(worker, "report_for", valid)
    assert auto_train.refresh_pullback(args, status)["state"] == "UPDATED"
    assert observed == {"data_dir": args.data_dir, "models_dir": args.models_root, "status_path": args.status_path}
    old = target.read_bytes()
    monkeypatch.setattr(worker, "report_for", lambda *a, **kw: {"dashboard": None})
    assert auto_train.refresh_pullback(args, status)["state"] == "NO_COMMON_HOLDOUT"
    def invalid(*args, **kwargs):
        raise ValueError("bad snapshot")
    monkeypatch.setattr(worker, "report_for", invalid)
    assert auto_train.refresh_pullback(args, status)["state"] == "BLOCKED"
    status["symbols"]["BTCUSD"]["state"] = "BLOCKED"
    assert auto_train.refresh_pullback(args, status)["state"] == "SKIPPED_INCOMPLETE_SNAPSHOTS"
    assert target.read_bytes() == old
