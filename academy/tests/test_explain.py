import json
from datetime import datetime, timezone

import pytest

from app.services import context, explain, indicators, market_data

# Thứ Hai 2024-03-04T00:00:00Z, nến H1 liên tiếp.
START = int(datetime(2024, 3, 4, tzinfo=timezone.utc).timestamp())
FLAT = (2000.0, 2003.0, 1997.0, 2000.0)  # biên 6 -> ATR14 = 6.0


def _write_tf(tmp_path, timeframe, bars):
    lines = ["time,open,high,low,close,volume,spread"]
    for t, o, h, low, c in bars:
        lines.append(f"{t},{o},{h},{low},{c},100,0.2")
    (tmp_path / f"XAUUSD_{timeframe}.csv").write_text("\n".join(lines) + "\n", encoding="utf-8")


def _bar(start_index, spec):
    return (START + start_index * 3600, spec[0], spec[1], spec[2], spec[3])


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


def _flat_series(count):
    return [_bar(i, FLAT) for i in range(count)]


@pytest.fixture()
def env(tmp_path, monkeypatch):
    """Kho dữ liệu riêng cho từng test; events.json trỏ tới file không tồn tại."""
    monkeypatch.setenv("MARKET_DATA_DIR", str(tmp_path))
    monkeypatch.setattr(context, "EVENTS_PATH", tmp_path / "events.json")
    market_data.clear_cache()
    explain._atr_cache.clear()
    explain._base_rate_cache.clear()
    return tmp_path


def _post(client, **overrides):
    payload = {
        "timeframe": "H1",
        "side": "buy",
        "entry_time": START + 120 * 3600,
        "exit_time": START + 121 * 3600,
        "entry": 2000.0,
        "exit": 2002.0,
        "sl": None,
        "tp": None,
        "reason": "manual",
    }
    payload.update(overrides)
    return client.post("/api/explain", json=payload)


def test_atr_series_matches_indicators_atr(env):
    bars = _flat_series(130)
    bars[122] = _bar(122, (2000.0, 2001.0, 1984.0, 1986.0))
    _write_tf(env, "H1", bars)
    rows = market_data.real_rows("H1")
    ours = explain._atr_series(rows)
    reference = indicators.atr([{"h": r[2], "l": r[3], "c": r[4]} for r in rows], 14)
    assert ours == reference


def test_explain_loss_due_to_news(env, client):
    bars = _flat_series(130)
    bars[122] = _bar(122, (2000.0, 2001.0, 1984.0, 1986.0))
    _write_tf(env, "H1", bars)
    key_t = START + 122 * 3600
    event = {
        "t": key_t - 300,
        "country": "EU",
        "code": "ecb-monetary-policy-press-conference",
        "name": "ECB Monetary Policy Press Conference",
        "impact": 3,
        "unit": 0,
        "mult": 0,
        "digits": 0,
        "actual": 1.0,
        "forecast": None,
        "previous": None,
        "revised": None,
    }
    (env / "calendar.json").write_text(json.dumps([event]), encoding="utf-8")
    response = _post(
        client,
        exit_time=START + 122 * 3600,
        exit=1994.0,
        sl=1994.0,
        reason="sl",
    )
    assert response.status_code == 200
    data = response.json()
    assert data["verdict"]["code"] == "market"
    assert data["verdict"]["label"] == "Chủ yếu do thị trường"
    assert [f["code"] for f in data["factors"]] == ["news_shock"]
    assert data["factors"][0]["group"] == "market"
    assert "trùng thời điểm" in data["factors"][0]["text"]
    assert data["key_bar"] == {"t": key_t, "range": 17.0, "shock": 2.83, "move": 16.0}
    assert [e["title"] for e in data["events"]] == ["Họp báo chính sách tiền tệ ECB"]
    assert all(e["country_name"] == "Khu vực euro" for e in data["events"])
    assert "ch4-l10" in data["lessons"]
    assert data["base_rate"] is None  # không có TP


def test_explain_loss_over_weekend_gap(env, client):
    bars = _flat_series(21)
    monday_open = START + 7 * 86400 + 22 * 3600  # Thứ Hai 22:00, sau cuối tuần
    bars.append((monday_open, 2012.0, 2014.0, 2010.0, 2013.0))
    _write_tf(env, "H1", bars)
    response = _post(
        client,
        side="sell",
        entry_time=START + 20 * 3600,
        exit_time=monday_open,
        entry=2000.0,
        exit=2012.0,
        sl=2006.0,
        reason="manual",
    )
    assert response.status_code == 200
    data = response.json()
    assert data["verdict"]["code"] == "avoidable"
    assert [f["code"] for f in data["factors"]] == ["weekend_gap"]
    assert "cuối tuần" in data["factors"][0]["text"]
    assert data["factors"][0]["group"] == "avoidable"
    assert data["verdict"]["title"] == "Giữ lệnh qua cuối tuần và gặp gap"
    assert data["verdict"]["title"] != data["verdict"]["label"]


def test_explain_known_event_news_inside_key_bar(env, client):
    """NFP 13:30 nằm giữa nến H1 mở 13:00; lệnh vào nến 10:00 vẫn phải nhận diện được."""
    bars = [_bar(i - 24, FLAT) for i in range(160)]
    bars[13 + 24] = _bar(13, (2000.0, 2001.0, 1984.0, 1986.0))  # nến then chốt 13:00
    bars[14 + 24] = _bar(14, (1986.5, 1987.5, 1985.5, 1986.5))
    _write_tf(env, "H1", bars)
    key_t = START + 13 * 3600
    in_entry_bar = {
        "t": START + 10 * 3600 + 1800,  # 10:30, tin trong nến vào lệnh: không tính
        "country": "US",
        "code": "ism-manufacturing-pmi",
        "name": "ISM Manufacturing PMI",
        "impact": 3,
        "unit": 0,
        "mult": 0,
        "digits": 1,
        "actual": 50.0,
        "forecast": None,
        "previous": None,
        "revised": None,
    }
    nfp = {
        "t": key_t + 1800,  # 13:30, giữa nến H1 13:00
        "country": "US",
        "code": "nonfarm-payrolls",
        "name": "Nonfarm Payrolls",
        "impact": 3,
        "unit": 4,
        "mult": 1,
        "digits": 0,
        "actual": 200.0,
        "forecast": None,
        "previous": None,
        "revised": None,
    }
    (env / "calendar.json").write_text(json.dumps([in_entry_bar, nfp]), encoding="utf-8")
    response = _post(
        client,
        entry_time=START + 10 * 3600,
        exit_time=START + 14 * 3600,
        exit=1986.5,
        sl=1994.0,
        reason="manual",
    )
    assert response.status_code == 200
    data = response.json()
    codes = [f["code"] for f in data["factors"]]
    assert codes == ["news_shock", "known_event"]
    known = data["factors"][1]
    assert "Việc làm phi nông nghiệp (NFP)" in known["text"]
    assert "PMI sản xuất ISM" not in known["text"]
    assert "ngược hướng lệnh" in known["text"]
    assert data["key_bar"]["t"] == key_t
    assert data["verdict"]["code"] == "avoidable"
    assert data["verdict"]["title"] == "Vào lệnh ngay trước tin đã có lịch"
    assert data["verdict"]["title"] != data["verdict"]["label"]
    assert "USD/oz" in data["verdict"]["text"]
    assert "lần rủi ro" in data["verdict"]["text"]


def test_explain_known_event_win_says_news_pushed_in_favor(env, client):
    """Lệnh lãi trùng tin đã biết trước: tin đẩy giá thuận hướng lệnh, nhưng là cược trước tin."""
    bars = [_bar(i - 24, FLAT) for i in range(160)]
    bars[13 + 24] = _bar(13, (2000.0, 2017.0, 1999.0, 2016.0))
    bars[14 + 24] = _bar(14, (2016.5, 2017.5, 2015.5, 2016.5))
    _write_tf(env, "H1", bars)
    nfp = {
        "t": START + 13 * 3600 + 1800,
        "country": "US",
        "code": "nonfarm-payrolls",
        "name": "Nonfarm Payrolls",
        "impact": 3,
        "unit": 4,
        "mult": 1,
        "digits": 0,
        "actual": 200.0,
        "forecast": None,
        "previous": None,
        "revised": None,
    }
    (env / "calendar.json").write_text(json.dumps([nfp]), encoding="utf-8")
    response = _post(
        client,
        entry_time=START + 10 * 3600,
        exit_time=START + 14 * 3600,
        exit=2016.5,
        sl=1994.0,
        tp=2016.5,
        reason="tp",
    )
    assert response.status_code == 200
    data = response.json()
    codes = [f["code"] for f in data["factors"]]
    assert "known_event" in codes
    known = next(f for f in data["factors"] if f["code"] == "known_event")
    assert "thuận hướng lệnh" in known["text"]
    assert "đặt cược trước" in known["text"]
    assert "ngược hướng" not in known["text"]
    assert data["verdict"]["code"] == "lucky_win"
    assert data["verdict"]["label"] == "Thắng nhưng có lỗi"
    assert data["verdict"]["title"] == "Vào lệnh ngay trước tin đã có lịch"


def test_explain_small_gap_is_not_gap(env, client):
    """Mở nến vượt SL nhưng lệch chưa tới 0.3·ATR so với giá đóng nến trước: không phải gap."""
    bars = _flat_series(130)
    bars[120] = _bar(120, (2000.0, 2001.0, 1992.0, 1993.0))  # đóng 1993, đã dưới SL
    bars[121] = _bar(121, (1993.2, 1994.2, 1992.2, 1992.7))  # mở lệch 0,2 (< 0.3·ATR = 1,86)
    _write_tf(env, "H1", bars)
    response = _post(
        client,
        exit_time=START + 121 * 3600,
        exit=1992.7,
        sl=1993.5,
        reason="manual",
    )
    assert response.status_code == 200
    data = response.json()
    codes = [f["code"] for f in data["factors"]]
    assert "gap" not in codes
    assert "weekend_gap" not in codes
    assert data["verdict"]["code"] == "normal"
    assert data["verdict"]["title"] == "Nhịp biến động bình thường"


def test_explain_meaningful_gap(env, client):
    """Mở nến vượt SL và lệch từ 0.3·ATR trở lên: tính là gap."""
    bars = _flat_series(130)
    bars[120] = _bar(120, (2000.0, 2001.0, 1990.0, 1990.5))
    bars[121] = _bar(121, (1993.5, 1994.5, 1991.0, 1992.0))  # mở lệch 3,0 (>= 1,8)
    _write_tf(env, "H1", bars)
    response = _post(
        client,
        exit_time=START + 121 * 3600,
        exit=1992.0,
        sl=1994.0,
        reason="manual",
    )
    assert response.status_code == 200
    data = response.json()
    codes = [f["code"] for f in data["factors"]]
    assert "gap" in codes
    assert data["verdict"]["code"] == "market"
    assert data["verdict"]["title"] == "Giá nhảy qua mức cắt lỗ"


def test_explain_same_bar_entry_exit(env, client):
    """Nến vào lệnh trùng nến ra: không lỗi, key_bar là chính nến đó."""
    bars = _flat_series(130)
    _write_tf(env, "H1", bars)
    response = _post(
        client,
        exit_time=START + 120 * 3600,
        exit=2001.0,
        sl=1994.0,
        reason="manual",
    )
    assert response.status_code == 200
    data = response.json()
    assert data["key_bar"]["t"] == START + 120 * 3600
    assert data["key_bar"]["move"] == 0.0
    assert data["verdict"]["code"] == "good_win"
    assert data["verdict"]["title"] == "Vào đúng bài và được trả công"


def test_explain_shock_without_news(env, client):
    bars = _flat_series(130)
    bars[122] = _bar(122, (2000.0, 2001.0, 1970.0, 1972.0))
    _write_tf(env, "H1", bars)
    response = _post(
        client,
        exit_time=START + 122 * 3600,
        exit=1994.0,
        sl=1994.0,
        reason="sl",
    )
    assert response.status_code == 200
    data = response.json()
    assert data["verdict"]["code"] == "market"
    assert [f["code"] for f in data["factors"]] == ["unexplained_shock"]
    assert "không ghi nhận" in data["factors"][0]["text"]
    assert data["key_bar"]["shock"] == 5.17
    assert data["coverage"] == {"calendar_to": None, "has_calendar": False}


def test_explain_news_drift_from_events(env, client):
    """Lệnh lỗ giá trôi ngược dần đúng lúc sự kiện events.json phủ nến then chốt: market."""
    bars = _flat_series(130)
    # Nến then chốt chỉ trôi xuống 6 USD (biên 6,5 ≈ bình thường, shock ~1,1 < 2).
    bars[122] = _bar(122, (1999.5, 2000.5, 1994.0, 1994.5))
    _write_tf(env, "H1", bars)
    (env / "events.json").write_text(
        json.dumps(
            [
                {
                    "id": "fed-2026-12",
                    "from": "2024-03-09T01:30Z",
                    "to": "2024-03-09T03:00Z",
                    "reveal": "2024-03-09T02:30Z",
                    "title": "Fed tăng lãi suất và báo hiệu còn tăng (kể cả diễn biến giá về sau)",
                    "flash": "Fed vừa giữ nguyên lãi suất.",
                }
            ],
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    response = _post(
        client,
        exit_time=START + 122 * 3600,
        exit=1994.0,
        sl=1994.0,
        reason="sl",
    )
    assert response.status_code == 200
    data = response.json()
    assert data["verdict"]["code"] == "market"
    assert [f["code"] for f in data["factors"]] == ["news_drift"]
    factor = data["factors"][0]
    assert factor["group"] == "market"
    assert factor["title"] == "Giá đi ngược khi thị trường phản ứng với tin lớn"
    # Câu nhắc sự kiện dùng flash trong «», không dùng title.
    assert "sự kiện «Fed vừa giữ nguyên lãi suất.»" in factor["text"]
    assert "Fed tăng lãi suất và báo hiệu còn tăng" not in factor["text"]
    assert "giảm 6,00 USD" in factor["text"]
    assert "không có cú giật lớn" in factor["text"]
    assert data["key_bar"]["move"] == 6.0
    assert data["verdict"]["title"] == "Giá đi ngược khi thị trường phản ứng với tin lớn"
    assert data["verdict"]["title"] != data["verdict"]["label"]
    assert data["verdict"]["text"].endswith(
        "Tin như vậy không có trong lịch, thứ bảo vệ bạn là cắt lỗ và khối lượng nhỏ."
    )
    # Mục news trả về giữ nguyên trường gốc gồm reveal và flash.
    assert data["news"][0]["flash"] == "Fed vừa giữ nguyên lãi suất."
    assert data["news"][0]["reveal"] == "2024-03-09T02:30Z"
    assert_no_forecast_keys(data)
    assert "theo lịch MT5" not in json.dumps(data, ensure_ascii=False)


def test_explain_news_drift_before_reveal(env, client):
    """Nến then chốt đóng trước reveal: thị trường chỉ mới bàn tán trước tin."""
    bars = _flat_series(130)
    bars[122] = _bar(122, (1999.5, 2000.5, 1994.0, 1994.5))
    _write_tf(env, "H1", bars)
    (env / "events.json").write_text(
        json.dumps(
            [
                {
                    "id": "fed-2026-12",
                    "from": "2024-03-09T01:30Z",
                    "to": "2024-03-09T05:00Z",
                    "reveal": "2024-03-09T03:00Z",  # nến then chốt đóng đúng lúc 03:00
                    "title": "Fed tăng lãi suất và báo hiệu còn tăng",
                    "flash": "Fed vừa giữ nguyên lãi suất.",
                }
            ],
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    response = _post(
        client,
        exit_time=START + 122 * 3600,
        exit=1994.0,
        sl=1994.0,
        reason="sl",
    )
    assert response.status_code == 200
    data = response.json()
    assert [f["code"] for f in data["factors"]] == ["news_drift"]
    factor = data["factors"][0]
    assert "đang bàn tán trước tin «Fed vừa giữ nguyên lãi suất.»" in factor["text"]
    assert "phản ứng với sự kiện" not in factor["text"]


def test_explain_news_shock_from_unexpected_event(env, client):
    """Nến sốc trùng sự kiện events.json (không có lịch): chữ 'sự kiện' + câu bảo vệ vốn."""
    bars = _flat_series(130)
    bars[122] = _bar(122, (2000.0, 2001.0, 1970.0, 1972.0))
    _write_tf(env, "H1", bars)
    (env / "events.json").write_text(
        json.dumps(
            [
                {
                    "id": "flash-crash",
                    "from": "2024-03-09T01:30Z",
                    "to": "2024-03-09T03:00Z",
                    "reveal": "2024-03-09T02:30Z",
                    "title": "Sập chớp nhoáng phiên Á (kể cả diễn biến giá về sau)",
                    "flash": "Khối lượng bán đột biến xuất hiện trong phiên Á.",
                }
            ],
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    response = _post(
        client,
        exit_time=START + 122 * 3600,
        exit=1994.0,
        sl=1994.0,
        reason="sl",
    )
    assert response.status_code == 200
    data = response.json()
    assert data["verdict"]["code"] == "market"
    assert [f["code"] for f in data["factors"]] == ["news_shock"]
    factor = data["factors"][0]
    assert "sự kiện «Khối lượng bán đột biến xuất hiện trong phiên Á.»" in factor["text"]
    assert "tin «" not in factor["text"]
    assert "Sập chớp nhoáng" not in factor["text"]
    assert "(thực tế" not in factor["text"]
    assert data["verdict"]["text"].endswith(
        "Tin như vậy không có trong lịch, thứ bảo vệ bạn là cắt lỗ và khối lượng nhỏ."
    )


def test_explain_news_shock_before_reveal(env, client):
    """Nến then chốt đóng trước reveal: viết 'thị trường bàn tán trước tin' thay cho
    'trùng thời điểm sự kiện'."""
    bars = _flat_series(130)
    bars[122] = _bar(122, (2000.0, 2001.0, 1970.0, 1972.0))
    _write_tf(env, "H1", bars)
    (env / "events.json").write_text(
        json.dumps(
            [
                {
                    "id": "flash-crash",
                    "from": "2024-03-09T01:30Z",
                    "to": "2024-03-09T05:00Z",
                    "reveal": "2024-03-09T03:30Z",  # sau khi nến then chốt đóng (03:00)
                    "title": "Sập chớp nhoáng phiên Á",
                    "flash": "Khối lượng bán đột biến xuất hiện trong phiên Á.",
                }
            ],
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    response = _post(
        client,
        exit_time=START + 122 * 3600,
        exit=1994.0,
        sl=1994.0,
        reason="sl",
    )
    assert response.status_code == 200
    data = response.json()
    assert [f["code"] for f in data["factors"]] == ["news_shock"]
    factor = data["factors"][0]
    pre_reveal_text = (
        "thị trường bàn tán trước tin «Khối lượng bán đột biến xuất hiện trong phiên Á.»"
    )
    assert pre_reveal_text in factor["text"]
    assert "trùng thời điểm sự kiện" not in factor["text"]
    assert data["verdict"]["text"].endswith(
        "Tin như vậy không có trong lịch, thứ bảo vệ bạn là cắt lỗ và khối lượng nhỏ."
    )


def test_explain_known_event_shows_actual_and_previous(env, client):
    """Tin có lịch kèm số thực tế/kỳ trước (kỳ trước lấy revised nếu có)."""
    bars = [_bar(i - 24, FLAT) for i in range(160)]
    bars[13 + 24] = _bar(13, (2000.0, 2001.0, 1984.0, 1986.0))
    bars[14 + 24] = _bar(14, (1986.5, 1987.5, 1985.5, 1986.5))
    _write_tf(env, "H1", bars)
    nfp = {
        "t": START + 13 * 3600 + 1800,
        "country": "US",
        "code": "nonfarm-payrolls",
        "name": "Nonfarm Payrolls",
        "impact": 3,
        "unit": 4,
        "mult": 1,
        "digits": 0,
        "actual": 261,
        "forecast": 195,
        "previous": 206,
        "revised": 263,
    }
    (env / "calendar.json").write_text(json.dumps([nfp]), encoding="utf-8")
    response = _post(
        client,
        entry_time=START + 10 * 3600,
        exit_time=START + 14 * 3600,
        exit=1986.5,
        sl=1994.0,
        reason="manual",
    )
    assert response.status_code == 200
    data = response.json()
    codes = [f["code"] for f in data["factors"]]
    assert codes == ["news_shock", "known_event"]
    numbers = "(thực tế 261 nghìn, kỳ trước 263 nghìn)"
    assert numbers in data["factors"][0]["text"]
    assert numbers in data["factors"][1]["text"]
    # Không còn chữ "dự báo ... theo lịch MT5" ở bất kỳ câu nào.
    assert "theo lịch MT5" not in json.dumps(data, ensure_ascii=False)
    assert "dự báo" not in data["verdict"]["text"]
    assert_no_forecast_keys(data)
    assert data["verdict"]["code"] == "avoidable"
    assert "kiểm tra lịch kinh tế" in data["verdict"]["text"]
    assert not data["verdict"]["text"].endswith(
        "Tin như vậy không có trong lịch, thứ bảo vệ bạn là cắt lỗ và khối lượng nhỏ."
    )


def test_explain_counter_trend(env, client):
    bars = []
    for i in range(130):
        o = round(2100 - 1.15 * i, 2)
        if i == 121:
            bars.append(_bar(121, (1960.85, 1961.85, 1951.85, 1952.85)))
        else:
            bars.append(_bar(i, (o, o + 1.0, o - 5.15, o - 1.15)))
    _write_tf(env, "H1", bars)
    entry_t = START + 120 * 3600
    h4_start = entry_t - 59 * 14400
    h4_bars = [
        (h4_start + k * 14400, 2200.0 - k, 2200.5 - k, 2197.0 - k, 2199.0 - k) for k in range(60)
    ]
    _write_tf(env, "H4", h4_bars)
    response = _post(
        client,
        entry_time=entry_t,
        exit_time=START + 121 * 3600,
        entry=1962.0,
        exit=1954.0,
        sl=1954.0,
        reason="sl",
    )
    assert response.status_code == 200
    data = response.json()
    assert data["verdict"]["code"] == "avoidable"
    assert [f["code"] for f in data["factors"]] == ["counter_trend"]
    assert data["factors"][0]["text"] == (
        "Lúc bạn mua, giá đang trong xu hướng giảm ở cả khung H1, H4 (EMA20 nằm dưới EMA50)."
    )


def test_explain_counter_trend_sell(env, client):
    """Lệnh bán đi ngược xu hướng tăng hai khung: câu giải thích cho người mới."""
    bars = []
    for i in range(130):
        o = round(1950 + 1.15 * i, 2)
        if i == 121:
            bars.append(_bar(121, (2089.15, 2098.15, 2088.15, 2097.15)))
        else:
            bars.append(_bar(i, (o, o + 5.15, o - 1.0, o + 1.15)))
    _write_tf(env, "H1", bars)
    entry_t = START + 120 * 3600
    h4_start = entry_t - 59 * 14400
    h4_bars = [
        (h4_start + k * 14400, 2000.0 + k, 2000.5 + k, 1997.0 + k, 1999.0 + k) for k in range(60)
    ]
    _write_tf(env, "H4", h4_bars)
    response = _post(
        client,
        side="sell",
        entry_time=entry_t,
        exit_time=START + 121 * 3600,
        entry=2088.0,
        exit=2096.0,
        sl=2096.0,
        reason="sl",
    )
    assert response.status_code == 200
    data = response.json()
    assert data["verdict"]["code"] == "avoidable"
    assert [f["code"] for f in data["factors"]] == ["counter_trend"]
    assert data["factors"][0]["text"] == (
        "Lúc bạn bán, giá đang trong xu hướng tăng ở cả khung H1, H4 (EMA20 nằm trên EMA50)."
    )


def test_explain_tight_sl(env, client):
    bars = _flat_series(130)
    bars[121] = _bar(121, (2000.0, 2001.0, 1995.0, 1996.0))
    _write_tf(env, "H1", bars)
    response = _post(
        client,
        exit_time=START + 121 * 3600,
        exit=1997.0,
        sl=1997.0,
        reason="sl",
    )
    assert response.status_code == 200
    data = response.json()
    assert data["verdict"]["code"] == "avoidable"
    codes = [f["code"] for f in data["factors"]]
    assert "tight_sl" in codes
    tight = next(f for f in data["factors"] if f["code"] == "tight_sl")
    assert data["factors"][0]["text"].count("ATR14") == 1
    assert "biến động" in tight["text"]
    assert "biên động" not in tight["text"]
    assert "USD/oz" in tight["text"]
    # Sau khi quét SL, giá về đúng entry + 1R (2003) -> yếu tố info kèm theo.
    assert "swept_then_right" in codes
    swept = next(f for f in data["factors"] if f["code"] == "swept_then_right")
    assert "vùng nhiễu" in swept["text"]
    assert "2,00 USD/oz" in swept["text"]
    assert "sau 1 nến" in swept["text"]
    assert "không phải lý do để bỏ cắt lỗ" in swept["text"]
    assert "đặt cắt lỗ xa hơn" not in swept["text"]


def test_explain_normal_loss(env, client):
    bars = _flat_series(130)
    bars[121] = _bar(121, (2000.0, 2003.0, 1992.0, 1994.0))
    _write_tf(env, "H1", bars)
    response = _post(
        client,
        exit_time=START + 121 * 3600,
        exit=1993.0,
        sl=1993.0,
        reason="sl",
    )
    assert response.status_code == 200
    data = response.json()
    assert data["verdict"]["code"] == "normal"
    assert data["verdict"]["label"] == "Thua bình thường"
    assert data["verdict"]["title"] == "Nhịp biến động bình thường"
    assert data["verdict"]["text"].startswith("Kết quả: lỗ 7,00 USD/oz (1,0 lần rủi ro)")
    assert [f["code"] for f in data["factors"]] == ["normal_noise"]
    assert data["factors"][0]["group"] == "normal"


def test_explain_normal_noise_with_offkey_news(env, client):
    """Có tin impact 3 trong lúc giữ lệnh nhưng không trùng nến then chốt: phải kể tin đó ra."""
    bars = _flat_series(130)
    bars[121] = _bar(121, (2000.0, 2003.0, 1992.0, 1994.0))
    _write_tf(env, "H1", bars)
    off_news = {
        "t": START + 120 * 3600 + 600,  # 10 phút sau khi vào lệnh, trước cửa sổ nến then chốt
        "country": "US",
        "code": "ism-manufacturing-pmi",
        "name": "ISM Manufacturing PMI",
        "impact": 3,
        "unit": 0,
        "mult": 0,
        "digits": 1,
        "actual": 50.0,
        "forecast": None,
        "previous": None,
        "revised": None,
    }
    (env / "calendar.json").write_text(json.dumps([off_news]), encoding="utf-8")
    response = _post(
        client,
        exit_time=START + 121 * 3600,
        exit=1993.0,
        sl=1993.0,
        reason="sl",
    )
    assert response.status_code == 200
    data = response.json()
    assert data["verdict"]["code"] == "normal"
    assert [f["code"] for f in data["factors"]] == ["normal_noise"]
    text = data["factors"][0]["text"]
    assert "Có tin «PMI sản xuất ISM» trong lúc bạn giữ lệnh" in text
    assert "không trùng lúc giá đi ngược mạnh nhất" in text
    assert "Không có tin" not in text


def test_explain_normal_noise_with_news_at_key_bar(env, client):
    """Tin impact 3 trùng nến then chốt nhưng biến động chưa quá mức bình thường."""
    bars = _flat_series(130)
    bars[121] = _bar(121, (2000.0, 2000.5, 1995.0, 1995.5))  # shock ~0,9: không phải sốc
    _write_tf(env, "H1", bars)
    key_news = {
        "t": START + 121 * 3600,
        "country": "US",
        "code": "ism-manufacturing-pmi",
        "name": "ISM Manufacturing PMI",
        "impact": 3,
        "unit": 0,
        "mult": 0,
        "digits": 1,
        "actual": 50.0,
        "forecast": None,
        "previous": None,
        "revised": None,
    }
    (env / "calendar.json").write_text(json.dumps([key_news]), encoding="utf-8")
    response = _post(
        client,
        exit_time=START + 121 * 3600,
        exit=1995.5,
        sl=1993.5,
        reason="manual",
    )
    assert response.status_code == 200
    data = response.json()
    assert data["verdict"]["code"] == "normal"
    assert [f["code"] for f in data["factors"]] == ["normal_noise"]
    text = data["factors"][0]["text"]
    assert "Có tin «PMI sản xuất ISM» trùng nến" in text
    assert "chưa vượt xa mức bình thường" in text


def test_explain_win_with_no_sl_is_lucky(env, client):
    bars = _flat_series(130)
    bars[121] = _bar(121, (2000.0, 2006.0, 1999.0, 2005.0))
    bars[122] = _bar(122, (2005.0, 2012.0, 2004.0, 2011.0))
    bars[123] = _bar(123, (2011.0, 2022.0, 2010.0, 2020.0))
    for i in range(124, 130):
        bars[i] = _bar(i, (2020.0, 2023.0, 2017.0, 2020.0))
    _write_tf(env, "H1", bars)
    response = _post(
        client,
        exit_time=START + 123 * 3600,
        exit=2020.0,
        tp=2020.0,
        reason="tp",
    )
    assert response.status_code == 200
    data = response.json()
    assert data["verdict"]["code"] == "lucky_win"
    assert data["verdict"]["label"] == "Thắng nhưng có lỗi"
    assert data["verdict"]["title"] == "Không đặt cắt lỗ"
    assert [f["code"] for f in data["factors"]] == ["no_sl"]
    assert data["base_rate"] is None
    assert data["after"] == {"hit_tp": True, "bars_to_tp": 1, "best_r": 0.25, "worst_r": -0.25}


def test_explain_clean_win_with_sl(env, client):
    bars = _flat_series(130)
    bars[121] = _bar(121, (2000.0, 2006.0, 1999.0, 2005.0))
    bars[122] = _bar(122, (2005.0, 2012.0, 2004.0, 2011.0))
    bars[123] = _bar(123, (2011.0, 2022.0, 2010.0, 2020.0))
    for i in range(124, 130):
        bars[i] = _bar(i, (2020.0, 2023.0, 2017.0, 2020.0))
    _write_tf(env, "H1", bars)
    response = _post(
        client,
        exit_time=START + 123 * 3600,
        exit=2020.0,
        sl=1993.0,
        tp=2020.0,
        reason="tp",
    )
    assert response.status_code == 200
    data = response.json()
    assert data["verdict"]["code"] == "good_win"
    assert data["verdict"]["title"] == "Vào đúng bài và được trả công"
    assert data["factors"] == []
    base = data["base_rate"]
    assert base is not None and base["n"] > 0
    assert set(data) == {
        "verdict",
        "factors",
        "key_bar",
        "events",
        "news",
        "macro",
        "after",
        "base_rate",
        "coverage",
        "lessons",
    }


def test_explain_flat_result(env, client):
    bars = _flat_series(130)
    _write_tf(env, "H1", bars)
    response = _post(
        client,
        exit_time=START + 121 * 3600,
        exit=2000.0,
        sl=1993.0,
        reason="manual",
    )
    assert response.status_code == 200
    data = response.json()
    assert data["verdict"]["code"] == "flat"
    assert data["verdict"]["label"] == "Hòa vốn"
    assert data["verdict"]["title"] == "Gần như hòa vốn"
    assert data["verdict"]["title"] != data["verdict"]["label"]


def test_explain_422_missing_bars(env, client):
    bars = _flat_series(130)
    _write_tf(env, "H1", bars)
    response = _post(client, entry_time=START + 120 * 3600 + 1800, sl=1994.0, exit=1994.0)
    assert response.status_code == 422
    assert "Nến vào lệnh" in response.json()["detail"]
    response = _post(client, exit_time=START + 300 * 3600, sl=1994.0, exit=1994.0)
    assert response.status_code == 422
    assert "Nến đóng lệnh" in response.json()["detail"]


def test_explain_422_exit_before_entry(env, client):
    bars = _flat_series(130)
    _write_tf(env, "H1", bars)
    response = _post(client, exit_time=START + 100 * 3600, sl=1994.0, exit=1994.0)
    assert response.status_code == 422
    assert "phải sau" in response.json()["detail"]


def test_explain_422_unknown_timeframe(env, client):
    bars = _flat_series(130)
    _write_tf(env, "H1", bars)
    response = _post(client, timeframe="X1")
    assert response.status_code == 422


def test_explain_503_without_data(tmp_path, monkeypatch, client):
    monkeypatch.setenv("MARKET_DATA_DIR", str(tmp_path))
    monkeypatch.setattr(context, "EVENTS_PATH", tmp_path / "events.json")
    market_data.clear_cache()
    explain._atr_cache.clear()
    response = _post(client)
    assert response.status_code == 503
    assert "Chưa có dữ liệu" in response.json()["detail"]


def test_base_rate_looks_ahead_200_bars(env, monkeypatch):
    """Tầm nhìn mỗi mẫu là 200 nến: TP chạm ở nến thứ 70 sau mẫu vẫn được đếm."""
    bars = _flat_series(300)
    bars[70] = _bar(70, (2000.0, 2010.0, 1997.0, 2000.0))  # TP (2006) chạm ở offset 70
    _write_tf(env, "H1", bars)
    rows = market_data.real_rows("H1")
    monkeypatch.setattr(explain, "BASE_RATE_MAX_SAMPLES", 1)  # chỉ lấy mẫu đầu tiên
    atr = [6.0] * len(rows)
    result = explain._compute_base_rate(rows, atr, 1, 1.0, 1.0)
    assert result["n"] == 1
    assert result["tp_first_pct"] == 100.0
    assert result["sl_first_pct"] == 0.0


def test_base_rate_contract_constants():
    assert explain.BASE_RATE_HORIZON == 200
    assert not hasattr(explain, "BASE_RATE_BATCH")


# ---- `now`: chặn lộ tin chưa công bố và diễn biến tương lai của phiên phát lại ----

HIDDEN_EVENT = {
    "id": "flash-crash",
    "from": "2024-03-09T01:30Z",
    "to": "2024-03-09T05:00Z",
    "reveal": "2024-03-09T02:30Z",  # sau giờ mở nến then chốt (02:00)
    "title": "Sập chớp nhoáng phiên Á (kể cả diễn biến giá về sau)",
    "flash": "Khối lượng bán đột biến xuất hiện trong phiên Á.",
}


def _write_events(env, items):
    (env / "events.json").write_text(json.dumps(items, ensure_ascii=False), encoding="utf-8")


def test_explain_with_now_hides_unannounced_event_shock(env, client):
    """Có now mà events.json có reveal > now: không nêu flash/title ở bất kỳ đâu.

    Yếu tố news_shock vẫn có nhưng kể bằng câu trung tính, mục news bị loại và
    after trả null.
    """
    bars = _flat_series(130)
    bars[122] = _bar(122, (2000.0, 2001.0, 1970.0, 1972.0))
    _write_tf(env, "H1", bars)
    _write_events(env, [HIDDEN_EVENT])
    key_t = START + 122 * 3600
    response = _post(
        client,
        exit_time=START + 122 * 3600,
        exit=1994.0,
        sl=1994.0,
        reason="sl",
        now=key_t,
    )
    assert response.status_code == 200
    data = response.json()
    assert data["verdict"]["code"] == "market"
    assert [f["code"] for f in data["factors"]] == ["news_shock"]
    factor = data["factors"][0]
    assert "chạy mạnh trước một tin lớn chưa công bố (sẽ mở khi phiên kết thúc)" in factor["text"]
    assert (
        "chạy mạnh trước một tin lớn chưa công bố (sẽ mở khi phiên kết thúc)"
        in data["verdict"]["text"]
    )
    raw = json.dumps(data, ensure_ascii=False)
    assert "Khối lượng bán đột biến" not in raw, "flash của tin chưa công bố không được lộ"
    assert "Sập chớp nhoáng" not in raw, "title của tin chưa công bố không được lộ"
    assert "«" not in raw, "không nhắc tin nào bằng dấu «» khi tin duy nhất chưa công bố"
    assert data["news"] == [], "mục tin chưa công bố phải bị loại khỏi news"
    assert data["after"] is None, "có now thì after phải là null"
    # Đối chiếu: phiên đã kết thúc (không now) thì kể flash bình thường và trả news.
    ended = _post(
        client,
        exit_time=START + 122 * 3600,
        exit=1994.0,
        sl=1994.0,
        reason="sl",
    ).json()
    assert (
        "sự kiện «Khối lượng bán đột biến xuất hiện trong phiên Á.»" in ended["factors"][0]["text"]
    )
    assert ended["news"][0]["id"] == "flash-crash"
    assert ended["after"] is not None


def test_explain_with_now_revealed_event_still_mentioned(env, client):
    """reveal <= now: tin đã công cộng tại mốc hiện tại, kể flash bình thường."""
    bars = _flat_series(130)
    bars[122] = _bar(122, (2000.0, 2001.0, 1970.0, 1972.0))
    _write_tf(env, "H1", bars)
    _write_events(env, [HIDDEN_EVENT])
    response = _post(
        client,
        exit_time=START + 122 * 3600,
        exit=1994.0,
        sl=1994.0,
        reason="sl",
        now=START + 122 * 3600 + 1800,  # 02:30, đúng lúc reveal
    )
    assert response.status_code == 200
    data = response.json()
    assert [f["code"] for f in data["factors"]] == ["news_shock"]
    assert (
        "sự kiện «Khối lượng bán đột biến xuất hiện trong phiên Á.»" in data["factors"][0]["text"]
    )
    assert data["news"][0]["id"] == "flash-crash"


def test_explain_with_now_hides_unannounced_event_drift(env, client):
    """Có now mà sự kiện phủ nến then chốt chưa công bố: news_drift dùng câu thay thế."""
    bars = _flat_series(130)
    # Nến then chốt chỉ trôi xuống 6 USD (shock ~1,1 < 2): nhánh news_drift.
    bars[122] = _bar(122, (1999.5, 2000.5, 1994.0, 1994.5))
    _write_tf(env, "H1", bars)
    _write_events(env, [HIDDEN_EVENT])
    key_t = START + 122 * 3600
    response = _post(
        client,
        exit_time=START + 122 * 3600,
        exit=1994.0,
        sl=1994.0,
        reason="sl",
        now=key_t,
    )
    assert response.status_code == 200
    data = response.json()
    assert data["verdict"]["code"] == "market"
    assert [f["code"] for f in data["factors"]] == ["news_drift"]
    factor = data["factors"][0]
    assert "chạy mạnh trước một tin lớn chưa công bố (sẽ mở khi phiên kết thúc)" in factor["text"]
    assert "giảm 6,00 USD" in factor["text"]
    raw = json.dumps(data, ensure_ascii=False)
    assert "Khối lượng bán đột biến" not in raw
    assert "Sập chớp nhoáng" not in raw
    assert data["news"] == []
    assert data["verdict"]["text"].endswith(
        "Tin như vậy không có trong lịch, thứ bảo vệ bạn là cắt lỗ và khối lượng nhỏ."
    )


def test_explain_with_now_drops_swept_and_after(env, client):
    """Có now: bỏ yếu tố swept_then_right và trả after=null vì chúng dùng nến tương lai."""
    bars = _flat_series(130)
    bars[121] = _bar(121, (2000.0, 2001.0, 1995.0, 1996.0))
    _write_tf(env, "H1", bars)
    now = START + 121 * 3600
    payload = {"exit_time": now, "exit": 1997.0, "sl": 1997.0, "reason": "sl"}
    data = _post(client, **payload, now=now).json()
    assert "swept_then_right" not in [f["code"] for f in data["factors"]]
    assert data["after"] is None
    ended = _post(client, **payload).json()
    assert "swept_then_right" in [f["code"] for f in ended["factors"]]
    assert ended["after"]["hit_tp"] is True


def test_explain_with_now_hides_calendar_actual_after_now(env, client):
    """Lịch kinh tế có t > now: không trả actual (danh sách events lẫn câu văn)."""
    bars = _flat_series(130)
    bars[122] = _bar(122, (2000.0, 2001.0, 1970.0, 1972.0))  # sốc: shock ~2,83
    _write_tf(env, "H1", bars)
    now = START + 122 * 3600
    past_t = START + 121 * 3600 + 600  # nến trước nến hiện tại, trước mốc now
    future_t = START + 122 * 3600 + 600  # trong nến hiện tại, sau mốc now

    def _calendar_item(t):
        return {
            "t": t,
            "country": "US",
            "code": "ism-manufacturing-pmi",
            "name": "ISM Manufacturing PMI",
            "impact": 3,
            "unit": 0,
            "mult": 0,
            "digits": 1,
            "actual": 50.0,
            "forecast": None,
            "previous": 49.0,
            "revised": None,
        }

    (env / "calendar.json").write_text(
        json.dumps([_calendar_item(past_t), _calendar_item(future_t)]), encoding="utf-8"
    )
    payload = {"exit_time": now, "exit": 1994.0, "sl": 1994.0, "reason": "sl"}
    data = _post(client, **payload, now=now).json()
    events_by_t = {event["t"]: event for event in data["events"]}
    assert events_by_t[future_t]["actual"] is None, "số thực tế sau now không được trả"
    assert events_by_t[past_t]["actual"] == "50,0", "sự kiện trước now vẫn có số"
    assert "(thực tế" not in json.dumps(data, ensure_ascii=False), (
        "câu văn cũng không được nêu số thực tế của tin sau now"
    )
    # Đối chiếu: phiên đã kết thúc thì trả đủ số trong cả câu văn lẫn danh sách.
    ended = _post(client, **payload).json()
    assert "(thực tế 50,0, kỳ trước 49,0)" in ended["factors"][0]["text"]
    ended_events = {event["t"]: event for event in ended["events"]}
    assert ended_events[future_t]["actual"] == "50,0"


def _known_event_codes(env, client, entry_hour, exit_hour):
    """Chuỗi H1 phẳng, nến 13:00 ngày START sập đúng lúc NFP 13:30 ra; trả mã các yếu tố."""
    bars = [_bar(i - 60, FLAT) for i in range(160)]
    bars[13 + 60] = _bar(13, (2000.0, 2001.0, 1984.0, 1986.0))
    _write_tf(env, "H1", bars)
    nfp = {
        "t": START + 13 * 3600 + 1800, "country": "US", "code": "nonfarm-payrolls",
        "name": "Nonfarm Payrolls", "impact": 3, "unit": 4, "mult": 1, "digits": 0,
        "actual": 200.0, "forecast": None, "previous": None, "revised": None,
    }  # fmt: skip
    (env / "calendar.json").write_text(json.dumps([nfp]), encoding="utf-8")
    response = _post(
        client,
        entry_time=START + entry_hour * 3600,
        exit_time=START + exit_hour * 3600,
        exit=1994.0,
        sl=1994.0,
        reason="sl",
    )
    assert response.status_code == 200
    return [f["code"] for f in response.json()["factors"]]


def test_known_event_counts_when_stopped_inside_the_news_bar(env, client):
    """Bị quét ngay trong nến có tin: tin ra giữa nến vẫn phải được nhận."""
    assert "known_event" in _known_event_codes(env, client, entry_hour=10, exit_hour=13)


def test_known_event_is_not_blamed_after_a_long_hold(env, client):
    """Vào lệnh hơn 24 giờ trước tin thì không gọi là vào sát tin."""
    codes = _known_event_codes(env, client, entry_hour=-14, exit_hour=13)
    assert "known_event" not in codes
    assert "news_shock" in codes


def test_medium_news_explains_a_very_large_bar(env, client):
    """Nến giật từ 3 lần trở lên trùng tin mức vừa thì không được gọi là nhịp bình thường."""
    bars = [_bar(i - 60, FLAT) for i in range(160)]
    bars[13 + 60] = _bar(13, (2000.0, 2001.0, 1960.0, 1962.0))
    _write_tf(env, "H1", bars)
    minutes = {
        "t": START + 13 * 3600 + 1800, "country": "US", "code": "retail-sales-mm",
        "name": "Retail Sales m/m", "impact": 2, "unit": 1, "mult": 0, "digits": 1,
        "actual": 0.5, "forecast": None, "previous": 0.1, "revised": None,
    }  # fmt: skip
    (env / "calendar.json").write_text(json.dumps([minutes]), encoding="utf-8")
    data = _post(
        client,
        entry_time=START + 10 * 3600,
        exit_time=START + 13 * 3600,
        exit=1994.0,
        sl=1994.0,
        reason="sl",
    ).json()
    assert "news_shock" in [f["code"] for f in data["factors"]]
    assert data["verdict"]["code"] == "market"


def test_news_gap_is_not_described_as_a_slow_drift(env, client):
    """Giá nhảy gap đúng lúc có sự kiện lớn thì không được viết là đi ngược dần."""
    bars = _flat_series(130)
    last_close = bars[121][4]
    top = last_close - 30.0
    bars[122] = _bar(122, (top, top + 1.0, top - 3.0, top - 2.0))
    _write_tf(env, "H1", bars)
    event = {
        "id": "su-kien", "from": "2024-03-09T01:30Z", "to": "2024-03-09T03:00Z",
        "reveal": "2024-03-09T01:30Z", "title": "Tiêu đề", "flash": "Có tin bất ngờ.",
    }  # fmt: skip
    (env / "events.json").write_text(json.dumps([event], ensure_ascii=False), encoding="utf-8")
    data = _post(client, exit_time=START + 122 * 3600, exit=top, sl=1994.0, reason="sl").json()
    text = json.dumps(data, ensure_ascii=False)
    assert "Có tin bất ngờ." in text
    assert "đi ngược dần" not in text
    assert "không có cú giật lớn" not in text
