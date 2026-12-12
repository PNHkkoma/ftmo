import pytest

from app.services import scenarios


def _assert_valid_bars(bars):
    for bar in bars:
        assert bar["h"] >= max(bar["o"], bar["c"])
        assert bar["l"] <= min(bar["o"], bar["c"])
        assert bar["h"] >= bar["l"]
        assert 1800.0 <= bar["l"] <= bar["h"] <= 4500.0
        assert bar["v"] > 0
        assert isinstance(bar["t"], int)


def test_catalog_has_at_least_12_scenarios():
    assert len(scenarios.list_scenarios()) >= 12


def test_levels_valid_with_minimum_counts():
    items = scenarios.list_scenarios()
    counts = {"de": 0, "trung_binh": 0, "kho": 0, "sieu_ky_la": 0}
    for item in items:
        assert item["level"] in counts, item
        counts[item["level"]] += 1
    assert counts["de"] >= 3
    assert counts["trung_binh"] >= 3
    assert counts["kho"] >= 3
    assert counts["sieu_ky_la"] >= 4


def test_list_contract(client):
    response = client.get("/api/scenarios")
    assert response.status_code == 200
    items = response.json()
    assert isinstance(items, list) and len(items) >= 12
    for item in items:
        assert set(item.keys()) == {"id", "title", "level", "summary"}
        assert item["id"] and item["title"] and item["summary"]
    ids = [item["id"] for item in items]
    assert len(ids) == len(set(ids))


def test_detail_contract_for_every_scenario(client):
    ids = [item["id"] for item in client.get("/api/scenarios").json()]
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
    }
    for scenario_id in ids:
        response = client.get(f"/api/scenarios/{scenario_id}")
        assert response.status_code == 200, scenario_id
        data = response.json()
        assert set(data.keys()) == expected_keys, scenario_id
        assert data["id"] == scenario_id
        assert data["timeframe"] in ("M15", "H1", "H4", "D1")
        assert isinstance(data["reveal_from"], int)
        assert 1 <= data["reveal_from"] < len(data["bars"])
        assert len(data["spread"]) == len(data["bars"])
        assert len(data["slippage"]) == len(data["bars"])
        assert all(v >= 0 for v in data["spread"])
        assert all(v >= 0 for v in data["slippage"])
        assert data["start_balance"] > 0
        assert data["context"] and data["objective"]
        assert isinstance(data["debrief"], list) and data["debrief"]
        _assert_valid_bars(data["bars"])


def test_detail_deterministic_per_seed(client):
    response = client.get("/api/scenarios/flash-crash")
    assert response.status_code == 200
    first = response.json()
    second = client.get("/api/scenarios/flash-crash").json()
    assert first == second
    # Seed khác nhau giữa các tình huống thì dữ liệu khác nhau.
    other = client.get("/api/scenarios/gap-cuoi-tuan").json()
    assert first["bars"] != other["bars"]


def test_detail_404_when_id_unknown(client):
    response = client.get("/api/scenarios/khong-ton-tai")
    assert response.status_code == 404
    assert response.json()["detail"]


def test_events_attached_to_bars(client):
    for item in client.get("/api/scenarios").json():
        data = client.get(f"/api/scenarios/{item['id']}").json()
        n = len(data["bars"])
        assert data["events"], item["id"]
        for event in data["events"]:
            assert set(event.keys()) == {"bar", "text"}
            assert isinstance(event["bar"], int)
            assert 0 <= event["bar"] < n
            assert event["text"]


def test_spread_profile_changes_during_news_windows(client):
    data = client.get("/api/scenarios/spread-gian-x20").json()
    normal = data["spread"][0]
    peak = max(data["spread"])
    assert peak >= normal * 20


def test_slippage_profile_changes_during_thin_liquidity(client):
    data = client.get("/api/scenarios/truot-gia-cuc-lon").json()
    normal = data["slippage"][0]
    peak = max(data["slippage"])
    assert peak >= normal * 10


def test_service_level_get_unknown_returns_none():
    assert scenarios.get_scenario("khong-co-tinh-huong-nay") is None


def test_service_level_bars_deterministic():
    first = scenarios.get_scenario("xu-huong-tang-sach")
    second = scenarios.get_scenario("xu-huong-tang-sach")
    assert first == second
    assert len(first["bars"]) == 120


@pytest.mark.parametrize(
    "scenario_id",
    [
        "xu-huong-tang-sach",
        "keo-ve-ho-tro",
        "di-ngang-bien-rong",
        "nfp-giat-hai-chieu",
        "pha-vo-gia",
        "fed-tang-lai-suat",
        "di-ngang-noise-can-sl",
        "dao-chieu-v",
        "khung-hoang-dia-chinh-tri",
        "flash-crash",
        "gap-cuoi-tuan",
        "spread-gian-x20",
        "truot-gia-cuc-lon",
        "gia-dung-im-bung-no",
        "bien-dong-hai-chieu-dien-loan",
    ],
)
def test_each_scenario_served(client, scenario_id):
    response = client.get(f"/api/scenarios/{scenario_id}")
    assert response.status_code == 200
    data = response.json()
    assert data["id"] == scenario_id
    assert len(data["bars"]) >= 70


UP_HINTS = ("bật lên", "bật vọt", "tăng mạnh", "bùng nổ", "hồi phục", "lực mua", "lập đỉnh mới")
DOWN_HINTS = ("lao xuống", "rơi sâu", "tuột", "bán tháo", "sụp", "tiếp tục bị bán", "lực bán")


def test_events_claiming_cost_normalization_match_profiles(client):
    for item in client.get("/api/scenarios").json():
        data = client.get(f"/api/scenarios/{item['id']}").json()
        for event in data["events"]:
            text = event["text"].lower()
            if "co về" not in text:
                continue
            bar = event["bar"]
            if "spread" in text:
                assert data["spread"][bar] == min(data["spread"]), (item["id"], bar)
            if "trượt" in text:
                assert data["slippage"][bar] == min(data["slippage"]), (item["id"], bar)


def test_events_with_direction_match_candle(client):
    for item in client.get("/api/scenarios").json():
        data = client.get(f"/api/scenarios/{item['id']}").json()
        for event in data["events"]:
            text = event["text"].lower()
            up = any(hint in text for hint in UP_HINTS)
            down = any(hint in text for hint in DOWN_HINTS)
            assert not (up and down), (item["id"], event["bar"], event["text"])
            candle = data["bars"][event["bar"]]
            if up:
                assert candle["c"] > candle["o"], (item["id"], event["bar"], event["text"])
            if down:
                assert candle["c"] < candle["o"], (item["id"], event["bar"], event["text"])


def test_gap_scenario_event_matches_open_price(client):
    data = client.get("/api/scenarios/gap-cuoi-tuan").json()
    bars = data["bars"]
    assert bars[28]["o"] / bars[27]["c"] - 1 >= 0.02
    open_vi = f"{bars[28]['o']:,.2f}".replace(",", " ").replace(".", ",").replace(" ", ".")
    gap_event = next(e for e in data["events"] if "Thứ Hai mở cửa" in e["text"])
    assert open_vi in gap_event["text"]


def test_keo_ve_ho_tro_support_zone_matches_pullback(client):
    data = client.get("/api/scenarios/keo-ve-ho-tro").json()
    assert "2.530–2.540" in data["context"]
    trough = min(b["l"] for b in data["bars"][42:76])
    assert 2530.0 <= trough <= 2540.0
    touch = next(e for e in data["events"] if "chạm lại vùng hỗ trợ" in e["text"])
    assert 2530.0 <= data["bars"][touch["bar"]]["l"] <= 2545.0


def test_bien_dong_hai_chieu_is_two_sided(client):
    data = client.get("/api/scenarios/bien-dong-hai-chieu-dien-loan").json()
    bars = data["bars"]
    ups = sum(1 for b in bars if b["c"] > b["o"])
    downs = sum(1 for b in bars if b["c"] < b["o"])
    assert ups >= 30 and downs >= 30
    assert bars[-1]["c"] > bars[0]["o"]


def test_no_wrong_devaluation_term_anywhere(client):
    for item in client.get("/api/scenarios").json():
        data = client.get(f"/api/scenarios/{item['id']}").json()
        blob = " ".join(
            [
                data["title"],
                data["context"],
                data["objective"],
                *data["debrief"],
                *(event["text"] for event in data["events"]),
            ]
        )
        assert "phá giá" not in blob, item["id"]
