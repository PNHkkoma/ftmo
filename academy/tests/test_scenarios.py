import json
from datetime import datetime, timezone
from pathlib import Path

import pytest

from app.services import context, market_data, scenarios

H1_FROM = "2024-03-25T00:00Z"
H1_TO = "2024-03-27T12:00Z"
M15_FROM = "2024-03-25T00:00Z"
M15_TO = "2024-03-25T12:00Z"


def _ts(iso: str) -> int:
    return int(datetime.fromisoformat(iso.replace("Z", "+00:00")).timestamp())


def _iso(ts: int) -> str:
    return datetime.fromtimestamp(ts, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _csv(path: Path, start_iso: str, hours: int, step: int, base: float = 2160.0) -> None:
    lines = ["time,open,high,low,close,volume,spread"]
    t0 = _ts(start_iso)
    for i in range(hours * 3600 // step):
        t = t0 + i * step
        o = c = base + 0.5 * i
        lines.append(f"{t},{o},{round(o + 1, 2)},{round(o - 1, 2)},{c},100,0.3")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def _event(t_iso, code, impact, actual, forecast, previous, unit=0, mult=0, digits=1):
    return {
        "t": _ts(t_iso),
        "country": "US",
        "code": code,
        "name": code.replace("-", " ").title(),
        "impact": impact,
        "unit": unit,
        "mult": mult,
        "digits": digits,
        "actual": actual,
        "forecast": forecast,
        "previous": previous,
        "revised": None,
    }


CALENDAR = [
    _event(
        "2024-03-25T14:30Z", "nonfarm-payrolls", 3, 303.0, 200.0, 270.0, unit=4, mult=1, digits=0
    ),
    _event("2024-03-25T12:00Z", "ism-manufacturing-pmi", 2, 50.3, 48.5, 47.8),
    _event("2024-03-26T09:30Z", "consumer-price-index-yy", 3, None, 3.1, 3.2, unit=1),
    _event(
        "2024-04-01T12:00Z", "nonfarm-payrolls", 3, 300.0, 210.0, 303.0, unit=4, mult=1, digits=0
    ),
]

NEWS = [
    {
        "id": "tin-thu",
        "from": "2024-03-26T08:00Z",
        "to": "2024-03-26T10:00Z",
        "reveal": "2024-03-26T08:30Z",
        "title": "Tin đã kiểm nguồn cho tình huống thử (kể cả diễn biến giá về sau)",
        "flash": "Tin thử vừa được công bố.",
        "sources": ["https://example.com/tin-thu"],
    },
    {
        "id": "tin-chua-cong-bo",
        "from": "2024-03-25T06:00Z",
        "to": "2024-03-25T20:00Z",
        "reveal": "2024-03-25T14:00Z",
        "title": "Tin công bố sau khi tình huống M15 kết thúc",
        "flash": "Tin này ra sau khi cửa sổ M15 đóng.",
        "sources": ["https://example.com/tin-chua-cong-bo"],
    },
]

TMP_SCENARIOS = [
    {
        "id": "thu-h1",
        "level": "de",
        "timeframe": "H1",
        "from": H1_FROM,
        "to": H1_TO,
        "start": 10,
        "title": "Tình huống thử H1",
        "summary": "Tóm tắt thử.",
        "context": "Bối cảnh thử.",
        "objective": "Mục tiêu thử.",
        "debrief": ["Bài học một.", "Bài học hai."],
    },
    {
        "id": "thu-m15",
        "level": "trung_binh",
        "timeframe": "M15",
        "from": M15_FROM,
        "to": M15_TO,
        "start": 5,
        "title": "Tình huống thử M15",
        "summary": "Tóm tắt thử M15.",
        "context": "Bối cảnh thử M15.",
        "objective": "Mục tiêu thử M15.",
        "debrief": ["Bài học M15."],
    },
]


@pytest.fixture()
def env(tmp_path, monkeypatch):
    _csv(tmp_path / "XAUUSD_H1.csv", "2024-03-24T00:00Z", 96, 3600)
    _csv(tmp_path / "XAUUSD_M15.csv", "2024-03-24T00:00Z", 48, 900)
    (tmp_path / "calendar.json").write_text(
        json.dumps(CALENDAR, ensure_ascii=False), encoding="utf-8"
    )
    (tmp_path / "events.json").write_text(json.dumps(NEWS, ensure_ascii=False), encoding="utf-8")
    (tmp_path / "scenarios.json").write_text(
        json.dumps(TMP_SCENARIOS, ensure_ascii=False), encoding="utf-8"
    )
    monkeypatch.setenv("MARKET_DATA_DIR", str(tmp_path))
    monkeypatch.setattr(scenarios, "SCENARIOS_PATH", tmp_path / "scenarios.json")
    monkeypatch.setattr(context, "EVENTS_PATH", tmp_path / "events.json")
    market_data.clear_cache()
    yield tmp_path
    market_data.clear_cache()


def test_list_contract(client, env):
    response = client.get("/api/scenarios")
    assert response.status_code == 200
    items = response.json()
    assert [item["id"] for item in items] == ["thu-h1", "thu-m15"]
    for item in items:
        assert set(item.keys()) == {"id", "title", "level", "summary"}
        assert item["title"] and item["summary"]


def test_detail_contract(client, env):
    expected_keys = {
        "id",
        "title",
        "level",
        "context",
        "objective",
        "timeframe",
        "reveal_from",
        "bars",
        "spread",
        "slippage",
        "events",
        "debrief",
        "start_balance",
        "period",
    }
    for scenario_id, n_bars, reveal in (("thu-h1", 61, 10), ("thu-m15", 49, 5)):
        data = client.get(f"/api/scenarios/{scenario_id}").json()
        assert set(data.keys()) == expected_keys, scenario_id
        assert data["id"] == scenario_id
        assert len(data["bars"]) == n_bars
        assert data["reveal_from"] == reveal
        assert len(data["spread"]) == n_bars
        assert all(value == 0.3 for value in data["spread"])
        assert data["slippage"] == [0.0] * n_bars
        assert data["start_balance"] == 10000.0
        for bar in data["bars"]:
            assert bar["h"] >= max(bar["o"], bar["c"])
            assert bar["l"] <= min(bar["o"], bar["c"])
            assert bar["s"] == 0.3
        assert data["period"]["from"] == _iso(data["bars"][0]["t"])
        assert data["period"]["to"] == _iso(data["bars"][-1]["t"])
        assert data["debrief"]


def test_bars_come_from_real_csv_slice(client, env):
    data = client.get("/api/scenarios/thu-h1").json()
    assert data["bars"][0]["t"] == _ts(H1_FROM)
    assert data["bars"][-1]["t"] == _ts(H1_TO)
    # CSV bắt đầu sớm hơn cửa sổ 24 giờ -> nến đầu của tình huống là bar thứ 24 của CSV.
    for i, bar in enumerate(data["bars"]):
        assert bar["c"] == round(2160.0 + 0.5 * (i + 24), 2)


def test_events_from_calendar_and_news(client, env):
    data = client.get("/api/scenarios/thu-h1").json()
    events = data["events"]
    kinds = [(event["kind"], event["t"]) for event in events]
    assert (_ts("2024-03-25T14:30Z"),) == tuple(
        t for kind, t in kinds if kind == "calendar" and t == _ts("2024-03-25T14:30Z")
    )
    by_t = {event["t"]: event for event in events}
    nfp = by_t[_ts("2024-03-25T14:30Z")]
    assert nfp["kind"] == "calendar"
    assert nfp["bar"] == 14
    assert "Việc làm phi nông nghiệp (NFP)" in nfp["text"]
    assert "303 nghìn" in nfp["text"]
    assert "dự báo" not in nfp["text"]
    ism = by_t[_ts("2024-03-25T12:00Z")]
    assert ism["kind"] == "calendar" and ism["bar"] == 12
    # Tin events.json đặt ở nến đầu tiên có t >= reveal (08:30), text là flash, kèm id.
    news = by_t[_ts("2024-03-26T08:30Z")]
    assert news["kind"] == "news"
    assert news["bar"] == 33
    assert news["id"] == "tin-thu"
    assert news["text"] == "Tin thử vừa được công bố."
    assert news["url"] == "https://example.com/tin-thu"
    # title (có thể kể diễn biến giá về sau) không bao giờ xuất hiện trong text.
    assert all("diễn biến giá" not in event["text"] for event in events)
    cpi = by_t[_ts("2024-03-26T09:30Z")]
    assert cpi["bar"] == 33
    assert cpi["text"] == "CPI theo năm sắp công bố, kỳ trước 3,2%."
    for event in events:
        expected = {"bar", "t", "text", "kind", "url"}
        if event["kind"] == "news":
            expected.add("id")
        else:
            expected |= {"title", "actual", "previous", "gold_move", "country_name", "impact"}
        assert set(event.keys()) == expected
        assert 0 <= event["bar"] < len(data["bars"])
    assert events == sorted(events, key=lambda item: (item["bar"], item["t"]))


def test_calendar_events_have_structured_fields(client, env):
    """Mục lịch kèm title/actual/previous/gold_move/country_name/impact (giữ text)."""
    data = client.get("/api/scenarios/thu-h1").json()
    by_t = {event["t"]: event for event in data["events"]}
    nfp = by_t[_ts("2024-03-25T14:30Z")]
    assert nfp["kind"] == "calendar"
    assert nfp["title"] == "Việc làm phi nông nghiệp (NFP)"
    assert nfp["actual"] == "303 nghìn"
    assert nfp["previous"] == "270 nghìn"
    assert nfp["country_name"] == "Mỹ"
    assert nfp["impact"] == 3
    # gold_move = giá đóng trừ giá mở của nến chứa tin.
    bar = data["bars"][nfp["bar"]]
    assert nfp["gold_move"] == round(bar["c"] - bar["o"], 2)
    # text vẫn giữ nguyên dạng câu mô tả.
    assert "Việc làm phi nông nghiệp (NFP): thực tế 303 nghìn, kỳ trước 270 nghìn." == nfp["text"]
    ism = by_t[_ts("2024-03-25T12:00Z")]
    assert ism["title"] == "PMI sản xuất ISM"
    assert ism["actual"] == "50,3"
    assert ism["previous"] == "47,8"
    assert ism["impact"] == 2
    assert ism["country_name"] == "Mỹ"
    # Tin chưa có số thực tế: actual None, previous vẫn có.
    cpi = by_t[_ts("2024-03-26T09:30Z")]
    assert cpi["title"] == "CPI theo năm"
    assert cpi["actual"] is None
    assert cpi["previous"] == "3,2%"
    # Mục news không kèm các trường lịch.
    news = by_t[_ts("2024-03-26T08:30Z")]
    assert "gold_move" not in news and "title" not in news


def test_news_ending_before_reveal_excluded(client, env):
    """Tình huống kết thúc trước reveal thì không có mục tin đó."""
    data = client.get("/api/scenarios/thu-m15").json()
    news_events = [event for event in data["events"] if event["kind"] == "news"]
    # Cửa sổ M15 đóng 12:00; tin "tin-chua-cong-bo" có reveal 14:00 -> không được đưa vào.
    assert news_events == []
    # Tin "tin-thu" có from trong cửa sổ nhưng reveal ngoài cửa sổ: cũng bị loại.
    assert all("chưa công bố" not in event["text"] for event in data["events"])


def test_events_outside_window_excluded(client, env):
    data = client.get("/api/scenarios/thu-m15").json()
    events = data["events"]
    # Chỉ sự kiện impact 2 tại 12:00 rơi vào cửa sổ M15; tin và NFP nằm ngoài.
    assert [event["bar"] for event in events] == [48]
    assert events[0]["kind"] == "calendar"
    assert events[0]["t"] == _ts("2024-03-25T12:00Z")


def test_api_scenario_has_no_forecast_keys(client, env):
    """/api/scenarios/{id}: không khóa forecast/surprise, không chữ "theo lịch MT5"."""
    data = client.get("/api/scenarios/thu-h1").json()
    _assert_no_forecast_keys(data)
    assert "theo lịch MT5" not in json.dumps(data, ensure_ascii=False)


def _assert_no_forecast_keys(node) -> None:
    if isinstance(node, dict):
        assert "forecast" not in node, node
        assert "surprise" not in node, node
        for value in node.values():
            _assert_no_forecast_keys(value)
    elif isinstance(node, list):
        for value in node:
            _assert_no_forecast_keys(value)


def test_detail_503_when_no_price_data(client, tmp_path, monkeypatch):
    empty = tmp_path / "trong"
    empty.mkdir()
    monkeypatch.setenv("MARKET_DATA_DIR", str(empty))
    monkeypatch.setattr(scenarios, "SCENARIOS_PATH", tmp_path / "scenarios.json")
    (tmp_path / "scenarios.json").write_text(
        json.dumps(TMP_SCENARIOS, ensure_ascii=False), encoding="utf-8"
    )
    market_data.clear_cache()
    try:
        response = client.get("/api/scenarios/thu-h1")
        assert response.status_code == 503
        assert "dữ liệu" in response.json()["detail"].lower()
    finally:
        market_data.clear_cache()


def test_detail_404_unknown(client, env):
    response = client.get("/api/scenarios/khong-ton-tai")
    assert response.status_code == 404


def test_service_level_unknown_returns_none(env):
    assert scenarios.get_scenario("khong-ton-tai") is None


def test_service_level_deterministic(env):
    first = scenarios.get_scenario("thu-h1")
    second = scenarios.get_scenario("thu-h1")
    assert first == second


def test_repo_scenarios_file_well_formed():
    """File scenarios.json trong repo phải đọc được và đủ trường, không cần giá."""
    specs = json.loads(scenarios.SCENARIOS_PATH.read_text(encoding="utf-8"))
    assert isinstance(specs, list) and len(specs) >= 12
    levels = {"de", "trung_binh", "kho", "sieu_ky_la"}
    counts = {level: 0 for level in levels}
    ids = set()
    for spec in specs:
        # id duy nhất, chỉ gồm chữ thường, số và gạch nối.
        assert spec["id"] and spec["id"] not in ids, spec["id"]
        assert all(part.isalnum() for part in spec["id"].split("-")), spec["id"]
        ids.add(spec["id"])
        assert spec["title"] and spec["summary"]
        assert spec["level"] in levels
        counts[spec["level"]] += 1
        assert spec["timeframe"] in market_data.TF_SECONDS
        assert _ts(spec["from"]) < _ts(spec["to"])
        assert isinstance(spec["start"], int) and spec["start"] >= 1
        assert spec["context"] and spec["objective"]
        assert isinstance(spec["debrief"], list) and spec["debrief"]
    for level in levels:
        assert counts[level] >= 3, level


def test_repo_events_data_contract():
    """events.json trong repo: mọi sự kiện có from <= reveal <= to và flash trung tính.

    flash là điều người giao dịch biết ngay lúc tin ra, không được nói giá đi đâu:
    cấm các cụm từ chỉ biến động giá của vàng.
    """
    events = json.loads(context.EVENTS_PATH.read_text(encoding="utf-8"))
    assert isinstance(events, list) and len(events) >= 20
    banned = (
        "giảm mạnh",
        "lao dốc đi cùng vàng",
        "đi cùng vàng",
        "vàng tăng",
        "vàng giảm",
        "bật",
        "sập",
    )
    for item in events:
        start = _ts(item["from"])
        reveal = _ts(item["reveal"])
        end = _ts(item["to"])
        assert start <= reveal <= end, item["id"]
        assert item["title"] and item["body"], item["id"]
        flash = item["flash"]
        assert flash and flash == flash.strip(), item["id"]
        lowered = flash.lower()
        for phrase in banned:
            assert phrase not in lowered, f"{item['id']}: flash chứa «{phrase}»"


def test_all_repo_scenarios_serve_with_real_data():
    """Khi máy có dữ liệu thật: mọi tình huống trong repo phải cắt nến và sinh sự kiện được.

    Không bắt buộc dữ liệu thật: thiếu thì skip, test tự động vẫn chạy được.
    """
    if not market_data.csv_path("H1").is_file():
        pytest.skip("Máy không có dữ liệu giá thật (MARKET_DATA_DIR), bỏ qua kiểm chạy thật.")
    news_items = {item["id"]: item for item in context.news_items()}
    market_data.clear_cache()
    try:
        items = scenarios.list_scenarios()
        assert items, "scenarios.json trong repo trống"
        for item in items:
            data = scenarios.get_scenario(item["id"])
            assert len(data["bars"]) >= 1, item["id"]
            assert len(data["spread"]) == len(data["bars"])
            assert data["reveal_from"] < len(data["bars"])
            assert data["period"]["from"] <= data["period"]["to"]
            for event in data["events"]:
                assert 0 <= event["bar"] < len(data["bars"])
                assert event["kind"] in {"calendar", "news"}
                assert event["text"]
                if event["kind"] == "news":
                    # Mục news có id và text là câu flash của sự kiện đó, không phải title.
                    source = news_items[event["id"]]
                    assert event["text"] == source["flash"]
                    assert event["text"] != source["title"]
                    # Tin chỉ xuất hiện từ lúc công chúng (reveal) trở đi.
                    assert event["t"] >= _ts(source["reveal"])
    finally:
        market_data.clear_cache()
