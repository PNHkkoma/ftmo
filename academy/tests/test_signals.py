"""Kiểm tra API luyện tín hiệu theo hợp đồng THIET-KE-V2.md.

Dữ liệu test là fixture nhỏ ghi vào tmp_path (không phụ thuộc MARKET_DATA_DIR
thật): một file CSV nến H1 và một drills.json dựng tay trỏ vào nến của CSV.
"""

import json
import re

import pytest

from app.services import market_data, signals

DRILL_KEYS = {
    "id",
    "type",
    "name",
    "timeframe",
    "bars",
    "future",
    "signal_index",
    "atr",
    "correct",
    "zone",
    "explanation",
    "checklist",
    "time",
    "stats",
    "spread",
}
ZONE_KEYS = {"from_index", "to_index", "price_low", "price_high"}
BASE_T = 1704067200  # 2024-01-01T00:00Z
N_BARS = 300

POOL_TYPES = (
    "breakout_retest",
    "pinbar_support",
    "macd_cross",
    "rsi_bull_divergence",
    "false_breakout",
    "choppy_no_trade",
)


def _bar_values(index: int) -> tuple:
    """Giá trị nến thứ index: dao động đều quanh 2000, tất định."""
    step = ((index * 37) % 13 - 6) / 10.0
    o = 2000.0 + ((index * 53) % 17 - 8) / 10.0
    c = o + step
    h = max(o, c) + 0.4
    low = min(o, c) - 0.4
    return o, h, low, c


def _write_h1_csv(path, count=N_BARS):
    lines = ["time,open,high,low,close,volume,spread"]
    for k in range(count):
        o, h, low, c = _bar_values(k)
        lines.append(f"{BASE_T + k * 3600},{o},{h},{low},{c},{100 + k},{0.35}")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def _t_of(index: int) -> int:
    return BASE_T + index * 3600


def _make_pool(with_stats=True):
    items = [
        {
            "type": "breakout_retest",
            "timeframe": "H1",
            "t": _t_of(195),
            "dir": "buy",
            "level": 2001.5,
            "detail": {"atr": 1.2345, "zone_from": 60},
        },
        {
            "type": "pinbar_support",
            "timeframe": "H1",
            "t": _t_of(190),
            "dir": "buy",
            "level": 1998.2,
            "detail": {"atr": 1.1, "zone_from": 80},
        },
        {
            "type": "macd_cross",
            "timeframe": "H1",
            "t": _t_of(185),
            "dir": "buy",
            "detail": {"atr": 0.9, "zone_from": 8},
        },
        {
            "type": "rsi_bull_divergence",
            "timeframe": "H1",
            "t": _t_of(180),
            "dir": "buy",
            "level": 1995.7,
            "detail": {"atr": 1.05, "zone_from": 55, "gap": 20, "rsi1": 28.4, "rsi2": 36.1},
        },
        {
            "type": "false_breakout",
            "timeframe": "H1",
            "t": _t_of(175),
            "dir": "sell",
            "level": 2002.9,
            "detail": {"atr": 0.98, "zone_from": 40},
        },
        {
            "type": "choppy_no_trade",
            "timeframe": "H1",
            "t": _t_of(170),
            "dir": "stand_aside",
            "detail": {"atr": 0.5, "zone_from": 39},
        },
    ]
    stats = {
        "breakout_retest": {"n": 300, "win_pct": 41.2, "avg_r": 0.15, "baseline_win_pct": 33.5},
        "pinbar_support": {"n": 210, "win_pct": 44.8, "avg_r": 0.03, "baseline_win_pct": 33.1},
        "macd_cross": {"n": 150, "win_pct": 39.3, "avg_r": -0.02, "baseline_win_pct": 33.9},
        "rsi_bull_divergence": {"n": 90, "win_pct": 52.2, "avg_r": 0.21, "baseline_win_pct": 34.4},
        "false_breakout": {"n": 260, "win_pct": 46.9, "avg_r": 0.09, "baseline_win_pct": 33.2},
        "choppy_no_trade": {"n": 120, "win_pct": None, "avg_r": None, "baseline_win_pct": None},
    }
    pool = {"built_at": 1790000000, "items": items}
    if with_stats:
        pool["stats"] = stats
    return pool


@pytest.fixture()
def pool_env(tmp_path, monkeypatch):
    """CSV nến thật + drills.json dựng tay trong tmp_path."""
    _write_h1_csv(tmp_path / "XAUUSD_H1.csv")
    pool = _make_pool()
    (tmp_path / "drills.json").write_text(json.dumps(pool, ensure_ascii=False), encoding="utf-8")
    monkeypatch.setenv("MARKET_DATA_DIR", str(tmp_path))
    market_data.clear_cache()
    signals.clear_cache()
    return pool


def test_types_endpoint(client):
    response = client.get("/api/signals/types")
    assert response.status_code == 200
    items = response.json()
    assert len(items) == 11
    for item in items:
        assert set(item.keys()) == {"id", "name", "description", "bias"}
        assert item["bias"] in {"long", "short", "none"}
        assert item["name"] and item["description"]
    ids = [item["id"] for item in items]
    assert len(ids) == len(set(ids))
    assert ids == signals.signal_type_ids()


@pytest.mark.parametrize("type_id", POOL_TYPES)
def test_drill_contract(client, type_id, pool_env):
    response = client.get(f"/api/signals/drill?type={type_id}&seed=7")
    assert response.status_code == 200
    data = response.json()
    assert set(data.keys()) == DRILL_KEYS
    assert data["type"] == type_id
    assert data["timeframe"] == "H1"
    assert data["correct"] in {"buy", "sell", "stand_aside"}
    assert re.fullmatch(r"m-\d+", data["id"])
    # id không lộ tên loại
    assert type_id not in data["id"]
    # 100 nến thật kết thúc đúng nến tín hiệu, 60 nến tương lai thật
    item = next(entry for entry in pool_env["items"] if entry["type"] == type_id)
    assert len(data["bars"]) == 100
    assert len(data["future"]) == 60
    assert data["signal_index"] == 99
    assert data["bars"][-1]["t"] == item["t"]
    assert data["time"] == item["t"]
    assert data["bars"][-1]["t"] + 3600 == data["future"][0]["t"]
    assert data["future"][-1]["t"] == data["bars"][-1]["t"] + 60 * 3600
    for bar in data["bars"] + data["future"]:
        assert set(bar.keys()) == {"t", "o", "h", "l", "c", "v", "s"}
        assert bar["h"] >= max(bar["o"], bar["c"])
        assert bar["l"] <= min(bar["o"], bar["c"])
    # spread theo nến thật, tối thiểu 0.20
    assert data["spread"] == 0.35
    # atr, stats, zone
    assert data["atr"] > 0
    zone = data["zone"]
    assert set(zone.keys()) == ZONE_KEYS
    assert zone["to_index"] == 99
    assert 0 <= zone["from_index"] < 99
    zone_bars = data["bars"][zone["from_index"] : zone["to_index"] + 1]
    assert zone["price_low"] == min(bar["l"] for bar in zone_bars)
    assert zone["price_high"] == max(bar["h"] for bar in zone_bars)
    assert data["explanation"] and "{" not in data["explanation"] and "}" not in data["explanation"]
    assert isinstance(data["checklist"], list) and all(data["checklist"])
    # stats pass-through từ drills.json
    expected_stats = pool_env["stats"][type_id]
    assert data["stats"] == expected_stats


def test_drill_deterministic_per_seed(pool_env):
    first = signals.build_drill("breakout_retest", 7)
    assert signals.build_drill("breakout_retest", 7) == first
    # pool test chỉ có một mẫu mỗi loại: mọi seed đều trúng mẫu đó, id giữ nguyên
    assert all(signals.build_drill("breakout_retest", s)["id"] == first["id"] for s in range(5))


def test_drill_random_type(client, pool_env):
    seen = set()
    for seed in range(10):
        response = client.get(f"/api/signals/drill?type=random&seed={seed}")
        assert response.status_code == 200
        data = response.json()
        assert data["type"] in POOL_TYPES
        assert set(data.keys()) == DRILL_KEYS
        seen.add(data["type"])
    assert len(seen) >= 2  # chọn loại đều nhau theo seed


def test_drill_id_stable_and_opaque(pool_env):
    for seed in range(10):
        drill = signals.build_drill("pinbar_support", seed)
        assert re.fullmatch(r"m-\d+", drill["id"])
        assert "pinbar" not in drill["id"]
        assert "support" not in drill["id"]


def test_drill_unknown_type_422(client, pool_env):
    response = client.get("/api/signals/drill?type=khong-ton-tai&seed=1")
    assert response.status_code == 422


def test_drill_bad_seed_422(client, pool_env):
    assert client.get("/api/signals/drill?type=macd_cross&seed=-1").status_code == 422
    assert client.get("/api/signals/drill?type=macd_cross&seed=2147483648").status_code == 422


def test_drill_503_without_drills_file(tmp_path, monkeypatch, client):
    _write_h1_csv(tmp_path / "XAUUSD_H1.csv")
    monkeypatch.setenv("MARKET_DATA_DIR", str(tmp_path))
    market_data.clear_cache()
    signals.clear_cache()
    response = client.get("/api/signals/drill?type=macd_cross&seed=1")
    assert response.status_code == 503
    assert "drills.json" in response.json()["detail"]


def test_drill_503_with_corrupt_drills_file(tmp_path, monkeypatch, client):
    _write_h1_csv(tmp_path / "XAUUSD_H1.csv")
    (tmp_path / "drills.json").write_text("khong phai json", encoding="utf-8")
    monkeypatch.setenv("MARKET_DATA_DIR", str(tmp_path))
    market_data.clear_cache()
    signals.clear_cache()
    assert client.get("/api/signals/drill?type=macd_cross&seed=1").status_code == 503


def test_drill_503_when_type_has_no_samples(tmp_path, monkeypatch, client):
    _write_h1_csv(tmp_path / "XAUUSD_H1.csv")
    pool = _make_pool()
    pool["items"] = [item for item in pool["items"] if item["type"] != "ema_pullback_up"]
    (tmp_path / "drills.json").write_text(json.dumps(pool), encoding="utf-8")
    monkeypatch.setenv("MARKET_DATA_DIR", str(tmp_path))
    market_data.clear_cache()
    signals.clear_cache()
    assert client.get("/api/signals/drill?type=ema_pullback_up&seed=1").status_code == 503


def test_drill_503_when_signal_bar_missing_from_csv(tmp_path, monkeypatch, client):
    _write_h1_csv(tmp_path / "XAUUSD_H1.csv", count=120)
    pool = _make_pool()  # mẫu ở chỉ số 170-195, vượt quá 120 nến của CSV
    (tmp_path / "drills.json").write_text(json.dumps(pool), encoding="utf-8")
    monkeypatch.setenv("MARKET_DATA_DIR", str(tmp_path))
    market_data.clear_cache()
    signals.clear_cache()
    response = client.get("/api/signals/drill?type=macd_cross&seed=1")
    assert response.status_code == 503
    assert "đủ dữ liệu" in response.json()["detail"]


def test_drill_503_when_not_enough_future_bars(tmp_path, monkeypatch, client):
    _write_h1_csv(tmp_path / "XAUUSD_H1.csv", count=210)  # chỉ số 170 + 60 = 230 > 209
    pool = _make_pool()
    pool["items"] = [item for item in pool["items"] if item["type"] == "choppy_no_trade"]
    (tmp_path / "drills.json").write_text(json.dumps(pool), encoding="utf-8")
    monkeypatch.setenv("MARKET_DATA_DIR", str(tmp_path))
    market_data.clear_cache()
    signals.clear_cache()
    response = client.get("/api/signals/drill?type=choppy_no_trade&seed=1")
    assert response.status_code == 503
    assert "tương lai" in response.json()["detail"]


def test_drill_503_when_item_detail_incomplete(tmp_path, monkeypatch, client):
    """Kho đề cũ thiếu gap/rsi trong chi tiết phân kỳ: 503, không 500."""
    _write_h1_csv(tmp_path / "XAUUSD_H1.csv")
    pool = _make_pool()
    for item in pool["items"]:
        if item["type"] == "rsi_bull_divergence":
            item["detail"] = {
                "atr": item["detail"]["atr"],
                "zone_from": item["detail"]["zone_from"],
            }
    (tmp_path / "drills.json").write_text(json.dumps(pool), encoding="utf-8")
    monkeypatch.setenv("MARKET_DATA_DIR", str(tmp_path))
    market_data.clear_cache()
    signals.clear_cache()
    response = client.get("/api/signals/drill?type=rsi_bull_divergence&seed=1")
    assert response.status_code == 503
    assert "build_drills" in response.json()["detail"]


def test_drill_503_without_price_csv(tmp_path, monkeypatch, client):
    (tmp_path / "drills.json").write_text(json.dumps(_make_pool()), encoding="utf-8")
    monkeypatch.setenv("MARKET_DATA_DIR", str(tmp_path))
    market_data.clear_cache()
    signals.clear_cache()
    assert client.get("/api/signals/drill?type=macd_cross&seed=1").status_code == 503


def test_build_drills_writes_valid_pool(tmp_path, monkeypatch, client):
    """Chạy thật build_drills trên dữ liệu nhỏ: ghi drills.json hợp lệ và lấy được đề."""
    from app import build_drills

    _write_h1_csv(tmp_path / "XAUUSD_H1.csv")
    monkeypatch.setenv("MARKET_DATA_DIR", str(tmp_path))
    market_data.clear_cache()
    signals.clear_cache()
    summary = build_drills.run()
    assert summary["scanned"] == ["H1"]
    pool_path = tmp_path / "drills.json"
    assert pool_path.is_file()
    # ghi tạm rồi đổi tên: không để lại file .tmp
    assert not list(tmp_path.glob("drills.json.tmp"))
    pool = json.loads(pool_path.read_text(encoding="utf-8"))
    assert set(pool.keys()) == {"built_at", "items", "stats"}
    for item in pool["items"]:
        assert set(item.keys()) <= {"type", "timeframe", "t", "dir", "level", "detail"}
        assert item["type"] in signals.signal_type_ids()
        assert item["dir"] in {"buy", "sell", "stand_aside"}
        assert {"atr", "zone_from"} <= set(item["detail"])
    # dữ liệu phẳng dao động nhỏ: chỉ mẫu nhiễu xuất hiện, đề lấy được thật
    types_found = {item["type"] for item in pool["items"]}
    assert "choppy_no_trade" in types_found
    response = client.get("/api/signals/drill?type=choppy_no_trade&seed=3")
    assert response.status_code == 200
    data = response.json()
    assert data["correct"] == "stand_aside"
    assert data["stats"]["n"] > 0 and data["stats"]["win_pct"] is None
