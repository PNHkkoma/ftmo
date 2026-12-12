import json
import os

import pytest

from app.services import context, market_data

H1_BASE = 1717718400  # 2024-06-07T00:00:00Z


def assert_no_forecast_keys(node) -> None:
    """Không phản hồi API nào được chứa khóa forecast/surprise ở bất kỳ đâu."""
    if isinstance(node, dict):
        assert "forecast" not in node, node
        assert "surprise" not in node, node
        for value in node.values():
            assert_no_forecast_keys(value)
    elif isinstance(node, list):
        for value in node:
            assert_no_forecast_keys(value)


def _write_h1(tmp_path, rows):
    lines = ["time,open,high,low,close,volume,spread"]
    lines += [f"{t},{o},{h},{low},{c},{v},{s}" for t, o, h, low, c, v, s in rows]
    (tmp_path / "XAUUSD_H1.csv").write_text("\n".join(lines) + "\n", encoding="utf-8")


@pytest.fixture()
def price_only(tmp_path, monkeypatch):
    _write_h1(tmp_path, [(H1_BASE + i * 3600, 2300, 2310, 2295, 2305, 100, 0.2) for i in range(14)])
    monkeypatch.setenv("MARKET_DATA_DIR", str(tmp_path))
    monkeypatch.setattr(context, "EVENTS_PATH", tmp_path / "events.json")
    market_data.clear_cache()
    return tmp_path


def test_format_number_vietnamese_style():
    assert context.format_number(272, 0) == "272"
    assert context.format_number(4.1, 1) == "4,1"
    assert context.format_number(1234.5, 1) == "1.234,5"
    assert context.format_number(-0.35, 2) == "-0,35"


def test_format_event_value_uses_unit_and_multiplier():
    event = {"actual": 272, "forecast": 185, "previous": 206, "unit": 4, "mult": 1, "digits": 0}
    assert context.format_event_value(event, "actual") == "272 nghìn"
    rate = {"actual": 4.1, "unit": 1, "mult": 0, "digits": 1}
    assert context.format_event_value(rate, "actual") == "4,1%"
    cftc = {"actual": 230.5, "unit": 12, "mult": 1, "digits": 1}
    assert context.format_event_value(cftc, "actual") == "230,5 nghìn vị thế"
    assert context.format_event_value({"actual": None}, "actual") is None


def test_exclusion_rules():
    assert context.is_excluded({"code": "10-year-note-auction"})
    assert context.is_excluded({"code": "eia-crude-oil-stocks-change"})
    assert context.is_excluded({"code": "baker-hughes-us-oil-rig-count"})
    assert context.is_excluded({"code": "cftc-sp-500-non-commercial-net-positions"})
    assert not context.is_excluded({"code": "cftc-gold-non-commercial-net-positions"})
    assert not context.is_excluded({"code": "nonfarm-payrolls"})


def test_is_relevant_keeps_only_gold_whitelist():
    # Mỹ: chỉ mã trong danh sách trắng được giữ.
    assert context.is_relevant({"country": "US", "code": "nonfarm-payrolls"})
    assert context.is_relevant({"country": "US", "code": "fomc-minutes"})
    assert context.is_relevant({"country": "US", "code": "fomc-economic-projections"})
    assert context.is_relevant({"country": "US", "code": "fed-chair-powell-testimony"})
    assert context.is_relevant({"country": "US", "code": "cftc-gold-non-commercial-net-positions"})
    assert not context.is_relevant({"country": "US", "code": "10-year-note-auction"})
    assert not context.is_relevant({"country": "US", "code": "ism-manufacturing-employment"})
    assert not context.is_relevant({"country": "US", "code": "exports"})
    assert not context.is_relevant({"country": "US", "code": "consumer-price-index"})
    assert not context.is_relevant({"country": "", "code": "nonfarm-payrolls"})
    # Nước khác: chỉ cặp (quốc gia, mã) trong danh sách, kể cả mã trùng tên Mỹ.
    assert context.is_relevant({"country": "EU", "code": "consumer-price-index-yy"})
    assert context.is_relevant({"country": "EU", "code": "ecb-interest-rate-decision"})
    assert context.is_relevant({"country": "EU", "code": "ecb-monetary-policy-press-conference"})
    assert context.is_relevant({"country": "GB", "code": "boe-interest-rate-decision"})
    assert context.is_relevant({"country": "CN", "code": "gdp-yy"})
    assert context.is_relevant({"country": "CN", "code": "manufacturing-pmi"})
    assert not context.is_relevant({"country": "GB", "code": "gdp-yy"})
    assert not context.is_relevant({"country": "JP", "code": "retail-sales-mm"})
    assert not context.is_relevant({"country": "EU", "code": "ecb-deposit-rate-decision"})


def test_country_name_in_vietnamese():
    assert context.country_name("US") == "Mỹ"
    assert context.country_name("EU") == "Khu vực euro"
    assert context.country_name("GB") == "Anh"
    assert context.country_name("JP") == "Nhật"
    assert context.country_name("CN") == "Trung Quốc"
    assert context.country_name("XX") is None
    item = context.calendar_item(
        {"t": 0, "country": "EU", "code": "ecb-interest-rate-decision"}, "H1"
    )
    assert item["country_name"] == "Khu vực euro"
    assert item["title"] == "Quyết định lãi suất ECB"


def test_whitelist_codes_all_have_vietnamese_titles():
    """Mọi mã trong danh sách trắng phải ra tiêu đề tiếng Việt, không rơi về tên gốc.

    Chạy được ở mọi máy (không cần dữ liệu thật): duyệt trực tiếp danh sách trắng.
    """
    banned = ("Decision", "Speech", "Exports", "Sales", "Claims", "Orders", "Rate", "Index")
    speech_names = {
        "fed-chair-powell-speech": "Fed Chair Powell Speech",
        "fed-chair-yellen-speech": "Fed Chair Yellen Speech",
        "ecb-president-draghi-speech": "ECB President Draghi Speech",
        "ecb-president-lagarde-speech": "ECB President Lagarde Speech",
    }
    events = [{"country": "US", "code": code} for code in sorted(context._RELEVANT_US)]
    events += [{"country": country, "code": code} for country, code in context._RELEVANT_OTHER]
    assert len(events) >= 50
    for event in events:
        name = speech_names.get(event["code"])
        if name:
            event["name"] = name
        title = context.event_title(event)
        assert title and title != (name or event["code"]), f"{event['code']} chưa có tên Việt"
        for word in banned:
            assert word not in title, f"{event['code']}: tiêu đề còn «{word}»: {title}"
        if name:
            assert title.startswith("Phát biểu của"), title


def test_real_calendar_titles_are_vietnamese():
    """Mọi mã được giữ từ calendar.json thật phải có tên tiếng Việt.

    Test chạy khi máy có dữ liệu thật; không thì bỏ qua cho máy CI trống.
    """
    events = [e for e in context.calendar_events() if context.is_relevant(e)]
    if not events:
        pytest.skip("Máy không có calendar.json thật, bỏ qua kiểm tên tiếng Việt.")
    banned = ("Decision", "Speech", "Exports", "Sales", "Claims", "Orders", "Rate", "Index")
    titles = [context.event_title(event) for event in events]
    assert len(titles) >= 30
    for title in titles:
        for word in banned:
            assert word not in title, f"Tiêu đề còn chữ tiếng Anh «{word}»: {title}"


def test_event_title_prefers_vietnamese_table():
    assert context.event_title({"code": "nonfarm-payrolls", "name": "Nonfarm Payrolls"}) == (
        "Việc làm phi nông nghiệp (NFP)"
    )
    assert context.event_title({"code": "very-rare-code", "name": "Some Index"}) == "Some Index"


def test_event_title_speech_rule():
    assert (
        context.event_title(
            {
                "code": "fomc-member-williams-speech",
                "name": "FOMC Member Williams Speech",
                "country": "US",
            }
        )
        == "Phát biểu của thành viên FOMC Williams"
    )
    assert (
        context.event_title(
            {
                "code": "fed-governor-bowman-speech",
                "name": "Fed Governor Bowman Speech",
                "country": "US",
            }
        )
        == "Phát biểu của thống đốc Fed Bowman"
    )
    assert (
        context.event_title(
            {
                "code": "fed-vice-chairman-clarida-speech",
                "name": "Fed Vice Chairman Clarida Speech",
                "country": "US",
            }
        )
        == "Phát biểu của Phó Chủ tịch Fed Clarida"
    )
    assert (
        context.event_title(
            {
                "code": "fed-vice-chair-for-supervision-barr-speech",
                "name": "Fed Vice Chair for Supervision Barr Speech",
                "country": "US",
            }
        )
        == "Phát biểu của Phó Chủ tịch phụ trách giám sát Fed Barr"
    )
    assert (
        context.event_title(
            {
                "code": "ecb-president-lagarde-speech",
                "name": "ECB President Lagarde Speech",
                "country": "EU",
            }
        )
        == "Phát biểu của Chủ tịch ECB Lagarde (Khu vực euro)"
    )
    assert (
        context.event_title(
            {
                "code": "boe-governor-bailey-speech",
                "name": "BoE Governor Bailey Speech",
                "country": "GB",
            }
        )
        == "Phát biểu của BoE Governor Bailey (Anh)"
    )
    assert (
        context.event_title(
            {
                "code": "pbc-governor-yi-speech",
                "name": "PBC Governor Yi Gang Speech",
                "country": "CN",
            }
        )
        == "Phát biểu của PBC Governor Yi Gang (Trung Quốc)"
    )


def test_event_title_new_vietnamese_names():
    assert context.event_title({"code": "fed-chair-powell-testimony"}) == (
        "Điều trần trước Quốc hội của Powell"
    )
    assert context.event_title({"code": "fed-chair-yellen-testimony"}) == (
        "Điều trần trước Quốc hội của Yellen"
    )
    assert context.event_title({"code": "consumer-confidence-index"}) == (
        "Niềm tin người tiêu dùng (Conference Board)"
    )
    assert context.event_title({"code": "leading-economic-index"}) == "Chỉ số kinh tế dẫn dắt"
    assert context.event_title({"code": "labor-force-participation-rate"}) == (
        "Tỷ lệ tham gia lực lượng lao động"
    )
    assert context.event_title({"code": "ecb-interest-rate-decision"}) == "Quyết định lãi suất ECB"
    assert context.event_title({"code": "boe-interest-rate-decision"}) == (
        "Quyết định lãi suất Anh (BoE)"
    )
    assert context.event_title({"code": "boj-interest-rate-decision"}) == (
        "Quyết định lãi suất Nhật Bản (BoJ)"
    )
    assert context.event_title({"code": "manufacturing-pmi"}) == "PMI sản xuất Trung Quốc"
    assert context.event_title({"code": "gdp-yy", "country": "CN"}) == "GDP Trung Quốc theo năm"
    assert context.event_title({"code": "gdp-yy", "name": "GDP y/y", "country": "GB"}) == "GDP y/y"
    assert context.event_title({"id": "fed-2026-12", "title": "Fed tăng lãi suất"}) == (
        "Fed tăng lãi suất"
    )


def test_pick_key_event_follows_priority():
    nfp = {"code": "nonfarm-payrolls", "impact": 3}
    ppi = {"code": "producer-price-index-mm", "impact": 3}
    retail = {"code": "retail-sales-mm", "impact": 3}
    rare = {"code": "chicago-pmi", "impact": 3}
    low_impact = {"code": "abc-xyz", "impact": 2}
    unexpected = {"id": "x", "title": "Sự kiện bất ngờ"}
    assert context.pick_key_event([]) is None
    assert context.pick_key_event([retail, ppi, nfp]) is nfp
    assert context.pick_key_event([rare, retail]) is retail
    assert context.pick_key_event([low_impact, rare]) is rare
    assert context.pick_key_event([unexpected, low_impact]) is low_impact
    assert context.pick_key_event([unexpected]) is unexpected


def test_actual_previous_str_and_format_previous():
    """Câu số liệu chỉ dùng thực tế và kỳ trước; kỳ trước lấy revised nếu có."""
    nfp = {"actual": 261, "previous": 206, "unit": 4, "mult": 1, "digits": 0}
    assert context.actual_previous_str(nfp) == "(thực tế 261 nghìn, kỳ trước 206 nghìn)"
    assert context.format_previous(nfp) == "206 nghìn"
    revised = {"actual": 261, "previous": 206, "revised": 270, "unit": 4, "mult": 1, "digits": 0}
    assert context.actual_previous_str(revised) == "(thực tế 261 nghìn, kỳ trước 270 nghìn)"
    assert context.format_previous(revised) == "270 nghìn"
    cpi = {"actual": 0.4, "previous": 0.3, "unit": 1, "mult": 0, "digits": 1}
    assert context.actual_previous_str(cpi) == "(thực tế 0,4%, kỳ trước 0,3%)"
    assert context.actual_previous_str({"actual": 261}) is None
    assert context.actual_previous_str({"previous": 206}) is None
    assert context.actual_previous_str({}) is None
    assert context.format_previous({"previous": None, "revised": None}) is None


def test_calendar_item_has_no_forecast_or_surprise(price_only):
    """Mục lịch trả ra không còn khóa forecast/surprise; previous ưu tiên revised."""
    event = {
        "t": H1_BASE + 12 * 3600,
        "country": "US",
        "code": "nonfarm-payrolls",
        "impact": 3,
        "unit": 4,
        "mult": 1,
        "digits": 0,
        "actual": 261,
        "forecast": 195,
        "previous": 206,
        "revised": 263,
    }
    item = context.calendar_item(event, "H1")
    assert item["actual"] == "261 nghìn"
    assert item["previous"] == "263 nghìn"
    assert "forecast" not in item
    assert "surprise" not in item


def test_gold_move_uses_bar_containing_event(price_only):
    # Nến 08:00 (mở 2300, đóng 2305) chứa tin lúc 08:20.
    assert context.gold_move("H1", H1_BASE + 8 * 3600 + 1200) == 5.0
    # Tin sau nến cuối cùng thì chưa có gold_move.
    assert context.gold_move("H1", H1_BASE + 14 * 3600) is None
    assert context.gold_move("H1", H1_BASE - 60) is None


def test_bar_index_counts_real_bars_across_weekend(tmp_path, monkeypatch):
    """bar_index đếm nến thật từ mốc, không chia thời gian (cuối tuần không có nến)."""
    rows = [(H1_BASE + i * 3600, 2300, 2310, 2295, 2305, 100, 0.2) for i in range(5)]
    monday_open = H1_BASE + 4 * 3600 + 3 * 86400  # nến đầu tuần sau, cách mốc 76 giờ
    rows.append((monday_open, 2300, 2310, 2295, 2305, 100, 0.2))
    rows.append((monday_open + 3600, 2300, 2310, 2295, 2305, 100, 0.2))
    _write_h1(tmp_path, rows)
    monkeypatch.setenv("MARKET_DATA_DIR", str(tmp_path))
    monkeypatch.setattr(context, "EVENTS_PATH", tmp_path / "missing.json")
    market_data.clear_cache()
    item = context.calendar_item({"t": monday_open + 3600 + 1800}, "H1", anchor_t=H1_BASE)
    assert item["bar_index"] == 6  # chỉ 6 nến sau mốc; chia thời gian sẽ ra 77


def test_news_between_intersects_and_keeps_original_fields(price_only):
    (price_only / "events.json").write_text(
        json.dumps(
            [
                {
                    "id": "nfp-2024-06",
                    "from": "2024-06-07T12:00Z",
                    "to": "2024-06-07T14:00Z",
                    "reveal": "2024-06-07T12:30Z",
                    "title": "Báo cáo việc làm tháng 6",
                    "flash": "Số việc làm Mỹ tháng 6 vừa được công bố.",
                }
            ],
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    inside = context.news_between(H1_BASE + 11 * 3600, H1_BASE + 13 * 3600)
    assert len(inside) == 1
    item = inside[0]
    # Giữ nguyên mọi trường gốc, gồm reveal và flash.
    assert item["id"] == "nfp-2024-06"
    assert item["title"] == "Báo cáo việc làm tháng 6"
    assert item["reveal"] == "2024-06-07T12:30Z"
    assert item["flash"] == "Số việc làm Mỹ tháng 6 vừa được công bố."
    assert item["from"] == "2024-06-07T12:00Z"
    assert item["to"] == "2024-06-07T14:00Z"
    assert context.news_between(H1_BASE, H1_BASE) == []


def test_macro_at_picks_latest_point_before_day(tmp_path, monkeypatch):
    series = {
        "DFII10": [
            ["2024-05-27", 2.0],
            ["2024-05-28", 2.05],
            ["2024-05-29", 2.1],
            ["2024-05-30", 2.15],
            ["2024-05-31", 2.2],
            ["2024-06-03", 2.25],
            ["2024-06-04", 2.3],
            ["2024-06-05", 2.35],
            ["2024-06-06", 2.4],
        ],
        "DTWEXBGS": [["2024-06-03", 105.0], ["2024-06-04", 104.8], ["2024-06-05", 104.6]],
    }
    (tmp_path / "macro.json").write_text(json.dumps(series), encoding="utf-8")
    monkeypatch.setenv("MARKET_DATA_DIR", str(tmp_path))
    market_data.clear_cache()
    macro = context.macro_at("2024-06-06")
    assert macro["real_yield"] == {"date": "2024-06-06", "value": 2.4, "change": 0.25}
    assert macro["dxy"] == {"date": "2024-06-05", "value": 104.6, "change": None}
    before = context.macro_at("2024-05-01")
    assert before["real_yield"] == {"date": None, "value": None, "change": None}


def test_build_context_combines_calendar_news_macro(price_only):
    calendar = [
        {
            "t": H1_BASE + 12 * 3600 + 1800,
            "country": "US",
            "code": "nonfarm-payrolls",
            "name": "Nonfarm Payrolls",
            "impact": 3,
            "unit": 4,
            "mult": 1,
            "digits": 0,
            "actual": 272,
            "forecast": 185,
            "previous": 206,
            "revised": None,
        },
        {
            "t": H1_BASE + 13 * 3600,
            "country": "US",
            "code": "10-year-note-auction",
            "name": "10-Year Note Auction",
            "impact": 3,
            "unit": 0,
            "mult": 0,
            "digits": 3,
            "actual": 4.3,
            "forecast": None,
            "previous": None,
            "revised": None,
        },
    ]
    (price_only / "calendar.json").write_text(json.dumps(calendar), encoding="utf-8")
    (price_only / "events.json").write_text(
        json.dumps(
            [
                {
                    "id": "nfp-2024-06",
                    "from": "2024-06-07T12:00Z",
                    "to": "2024-06-07T14:00Z",
                    "reveal": "2024-06-07T12:30Z",
                    "title": "Báo cáo việc làm tháng 6",
                    "flash": "Số việc làm Mỹ tháng 6 vừa được công bố.",
                }
            ],
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    (price_only / "macro.json").write_text(
        json.dumps({"DFII10": [["2024-06-06", 2.25]], "DTWEXBGS": [["2024-06-06", 104.5]]}),
        encoding="utf-8",
    )
    data = context.build_context("H1", H1_BASE, H1_BASE + 2 * 86400)
    assert [c["title"] for c in data["calendar"]] == ["Việc làm phi nông nghiệp (NFP)"]
    item = data["calendar"][0]
    assert item["actual"] == "272 nghìn"
    assert item["previous"] == "206 nghìn"
    assert item["bar_index"] == 12  # nến chứa tin: 12:00 -> nến thứ 12 trong ngày
    assert item["gold_move"] == 5.0
    # Khóa forecast/surprise bị bỏ khỏi mục lịch.
    assert "forecast" not in item
    assert "surprise" not in item
    # Mục news giữ nguyên trường gốc, gồm reveal và flash.
    news = data["news"][0]
    assert news["id"] == "nfp-2024-06"
    assert news["reveal"] == "2024-06-07T12:30Z"
    assert news["flash"] == "Số việc làm Mỹ tháng 6 vừa được công bố."
    assert news["title"] == "Báo cáo việc làm tháng 6"
    assert data["macro"]["real_yield"]["value"] == 2.25


def test_api_context_news_has_reveal_flash_and_no_forecast(client, price_only):
    """/api/context: mục news trả đủ trường gốc (reveal, flash); không khóa forecast/surprise."""
    (price_only / "events.json").write_text(
        json.dumps(
            [
                {
                    "id": "nfp-2024-06",
                    "from": "2024-06-07T12:00Z",
                    "to": "2024-06-07T14:00Z",
                    "reveal": "2024-06-07T12:30Z",
                    "title": "Báo cáo việc làm tháng 6",
                    "flash": "Số việc làm Mỹ tháng 6 vừa được công bố.",
                }
            ],
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    response = client.get(f"/api/context?timeframe=H1&from={H1_BASE}&to={H1_BASE + 86400}")
    data = response.json()
    news = data["news"][0]
    assert news["reveal"] == "2024-06-07T12:30Z"
    assert news["flash"] == "Số việc làm Mỹ tháng 6 vừa được công bố."
    assert_no_forecast_keys(data)
    assert "theo lịch MT5" not in json.dumps(data, ensure_ascii=False)


def test_calendar_coverage(price_only):
    (price_only / "calendar.json").write_text(
        json.dumps(
            [
                {"t": 100, "actual": 1.0},
                {"t": 200, "actual": None},
                {"t": 300, "actual": 2.0},
            ]
        ),
        encoding="utf-8",
    )
    assert context.calendar_coverage() == {"calendar_to": 300, "has_calendar": True}


def test_context_without_any_files_returns_empty_parts(tmp_path, monkeypatch):
    monkeypatch.setenv("MARKET_DATA_DIR", str(tmp_path))
    monkeypatch.setattr(context, "EVENTS_PATH", tmp_path / "missing.json")
    market_data.clear_cache()
    data = context.build_context("H1", H1_BASE, H1_BASE + 3600)
    assert data["calendar"] == []
    assert data["news"] == []
    assert data["macro"]["real_yield"]["value"] is None


def test_build_context_rejects_unknown_timeframe():
    with pytest.raises(ValueError):
        context.build_context("X1", 0, 3600)


def test_api_context_rejects_range_over_60_days(client, price_only):
    response = client.get(f"/api/context?timeframe=H1&from={H1_BASE}&to={H1_BASE + 61 * 86400}")
    assert response.status_code == 422
    assert "60 ngày" in response.json()["detail"]
    ok = client.get(f"/api/context?timeframe=H1&from={H1_BASE}&to={H1_BASE + 60 * 86400}")
    assert ok.status_code == 200


def test_api_context_rejects_inverted_range(client, price_only):
    response = client.get(f"/api/context?timeframe=H1&from={H1_BASE}&to={H1_BASE}")
    assert response.status_code == 422
    assert "phải sau" in response.json()["detail"]


def test_json_cache_reuses_until_mtime_changes(tmp_path, monkeypatch):
    path = tmp_path / "calendar.json"
    path.write_text(json.dumps([{"t": 1}]), encoding="utf-8")
    monkeypatch.setenv("MARKET_DATA_DIR", str(tmp_path))
    market_data.clear_cache()
    assert context.calendar_events() == [{"t": 1}]
    old = path.stat().st_mtime
    path.write_text(json.dumps([{"t": 2}]), encoding="utf-8")
    os.utime(path, (old, old))
    assert context.calendar_events() == [{"t": 1}]
    os.utime(path, (old + 5, old + 5))
    assert context.calendar_events() == [{"t": 2}]
    market_data.clear_cache()
