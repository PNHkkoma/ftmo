import json
from datetime import datetime, timezone
from pathlib import Path

import pytest

from app.services import experiments, library, market_data

BASE = int(datetime(2024, 6, 3, tzinfo=timezone.utc).timestamp())  # 2024-06-03T00:00Z

EVENTS = [
    {
        "id": "e1",
        "from": "2024-06-03T02:00Z",
        "to": "2024-06-03T05:00Z",
        "title": "Sự kiện thử trong vùng dữ liệu",
        "sources": ["https://example.com/a"],
    },
    {
        "id": "e2",
        "from": "2030-01-01T00:00Z",
        "to": "2030-01-02T00:00Z",
        "title": "Sự kiện tương lai",
        "sources": [],
    },
]

# Sự kiện bắt đầu đúng giờ nghỉ (nến 05:00 đóng 06:00, nến sau mở 07:00):
# file H1 fixture thiếu nến 06:00 nên không nến nào "chứa" mốc 06:00.
GAP_EVENT = {
    "id": "e3",
    "from": "2024-06-03T06:00Z",
    "to": "2024-06-03T08:00Z",
    "title": "Sự kiện mở đầu trong gap nghỉ giờ",
    "sources": [],
}


def _write_h1(path, count=48):
    lines = ["time,open,high,low,close,volume,spread"]
    for i in range(count):
        if i == 6:
            continue  # tạo gap nghỉ giờ giữa dữ liệu
        c = 2300.0 + i
        lines.append(f"{BASE + i * 3600},{c},{c + 1},{c - 1},{c},100,0.2")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def _write_d1(path, count=260):
    lines = ["time,open,high,low,close,volume,spread"]
    t0 = 1262304000  # 2010-01-01
    for i in range(count):
        price = 100.0 + i * 0.1
        lines.append(f"{t0 + i * 86400},{price},{price + 1},{price - 1},{price},100,0.2")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


@pytest.fixture()
def env(tmp_path, monkeypatch):
    _write_h1(tmp_path / "XAUUSD_H1.csv")
    (tmp_path / "events.json").write_text(
        json.dumps([*EVENTS, GAP_EVENT], ensure_ascii=False), encoding="utf-8"
    )
    monkeypatch.setenv("MARKET_DATA_DIR", str(tmp_path))
    monkeypatch.setattr(library.context, "EVENTS_PATH", tmp_path / "events.json")
    market_data.clear_cache()
    yield tmp_path
    market_data.clear_cache()


@pytest.fixture()
def env_with_d1(env):
    _write_d1(env / "XAUUSD_D1.csv")
    return env


def test_event_move_computed_from_h1(env):
    items = library.list_events()
    assert items[0]["id"] == "e1"
    # before = mở nến chứa 02:00 (2302); after = đóng nến chứa 05:00 (2305).
    assert items[0]["move"] == {
        "before": 2302.0,
        "after": 2305.0,
        "high": 2306.0,
        "low": 2301.0,
        "change_pct": 0.13,
        "high_pct": 0.17,
        "low_pct": -0.04,
    }
    # Sự kiện ở tương lai, ngoài vùng dữ liệu -> move null, không sinh số thay thế.
    assert items[1]["move"] is None
    # Sự kiện bắt đầu trong gap nghỉ giờ: lấy nến đầu tiên mở sau mốc (07:00, mở 2307).
    assert items[2]["move"] == {
        "before": 2307.0,
        "after": 2308.0,
        "high": 2309.0,
        "low": 2306.0,
        "change_pct": 0.04,
        "high_pct": 0.09,
        "low_pct": -0.04,
    }


def test_event_move_none_without_price_data(tmp_path, monkeypatch):
    monkeypatch.setenv("MARKET_DATA_DIR", str(tmp_path))
    monkeypatch.setattr(library.context, "EVENTS_PATH", tmp_path / "events.json")
    (tmp_path / "events.json").write_text(json.dumps(EVENTS), encoding="utf-8")
    market_data.clear_cache()
    try:
        assert all(item["move"] is None for item in library.list_events())
    finally:
        market_data.clear_cache()


def test_api_events(client, env):
    response = client.get("/api/events")
    assert response.status_code == 200
    items = response.json()
    assert len(items) == 3
    assert set(items[0]["move"]) == {
        "before",
        "after",
        "high",
        "low",
        "change_pct",
        "high_pct",
        "low_pct",
    }
    assert items[0]["title"] == EVENTS[0]["title"]


def test_api_legends_structure_without_data(client, env):
    response = client.get("/api/legends")
    assert response.status_code == 200
    items = response.json()
    assert len(items) >= 10
    for item in items:
        assert "experiment_result" in item
        # Không có dữ liệu D1 -> phép thử lỗi -> null, trang vẫn 200.
        assert item["experiment_result"] is None


def test_legends_one_experiment_failure_does_not_break_page(client, env, monkeypatch):
    def fake_run(key):
        if key == "sma200":
            raise RuntimeError("phép thử hỏng")
        return {
            "title": "Phép thử",
            "rows": [{"label": "a", "value": "1"}],
            "conclusion": "kết luận",
        }

    monkeypatch.setattr(library.experiments, "run", fake_run)
    response = client.get("/api/legends")
    assert response.status_code == 200
    items = response.json()
    by_id = {item["id"]: item for item in items}
    assert by_id["paul-tudor-jones"]["experiment_result"] is None  # experiment sma200
    assert by_id["turtles"]["experiment_result"]["title"] == "Phép thử"  # dot_pha_20
    assert by_id["lassonde-schulich"]["experiment_result"] is None  # không gắn phép thử


def test_legends_use_real_experiments_when_data_available(client, env_with_d1):
    response = client.get("/api/legends")
    assert response.status_code == 200
    items = response.json()
    ptj = next(item for item in items if item["id"] == "paul-tudor-jones")
    assert ptj["experiment"] == "sma200"
    assert isinstance(ptj["experiment_result"], dict)
    assert set(ptj["experiment_result"]) == {"title", "rows", "conclusion"}
    # Phép thử cần dữ liệu 2011 không chạy được trên D1 nhỏ -> null mà không hỏng trang.
    buffett = next(item for item in items if item["id"] == "warren-buffett")
    assert buffett["experiment"] == "mua_dinh_2011"
    assert buffett["experiment_result"] is None


def test_experiment_keys_in_legends_exist():
    # Mỗi phép thử trong legends phải tồn tại trong bảng của services.experiments.
    for legend in library._load_legends():
        key = legend.get("experiment")
        if key:
            assert key in experiments.experiment_ids(), key


def test_all_experiments_run_with_real_data():
    """Khi máy có dữ liệu D1 thật: cả 11 phép thử phải tính được, không lỗi.

    Không bắt buộc dữ liệu thật: thiếu thì skip, test tự động vẫn chạy được.
    """
    if not market_data.csv_path("D1").is_file():
        pytest.skip("Máy không có dữ liệu giá thật (MARKET_DATA_DIR), bỏ qua kiểm chạy thật.")
    market_data.clear_cache()
    try:
        ids = experiments.experiment_ids()
        assert len(ids) == 11
        for key in ids:
            result = experiments.run(key)
            assert set(result) == {"title", "rows", "conclusion"}, key
            assert result["rows"] and result["conclusion"], key
    finally:
        market_data.clear_cache()


def test_legends_file_is_well_formed():
    legends = library._load_legends()
    assert len(legends) >= 10
    for legend in legends:
        assert legend["id"] and legend["name"] and legend["lesson"]
        assert Path(library.LEGENDS_PATH).is_file()
