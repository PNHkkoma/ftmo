import json
from datetime import datetime, timezone

import pytest

from app.services import analysis as analysis_service
from app.services import context, market_data

TREND_VALUES = {"tang", "giam", "di_ngang"}
FIB_RATIOS = ("23.6", "38.2", "50.0", "61.8", "78.6")
PIVOT_KEYS = {"p", "r1", "s1", "r2", "s2", "r3", "s3"}

BASE = int(datetime(2024, 1, 1, tzinfo=timezone.utc).timestamp())
AT_100H = BASE + 100 * 3600
AS_OF_FULL = BASE + 399 * 3600  # 2024-01-17T15:00:00Z

BULL_FUNDAMENTALS = {
    "real_yield": "down",
    "dxy": "down",
    "fed": "dovish",
    "geopolitics": "high",
    "cb_buying": "strong",
}
BEAR_FUNDAMENTALS = {
    "real_yield": "up",
    "dxy": "up",
    "fed": "hawkish",
    "geopolitics": "normal",
    "cb_buying": "weak",
}

CALENDAR = [
    {
        "t": BASE + 14 * 86400 + 14 * 3600 + 1800,  # 2024-01-15T14:30Z, trong 7 ngày trước
        "country": "US",
        "code": "nonfarm-payrolls",
        "name": "Nonfarm Payrolls",
        "impact": 3,
        "unit": 4,
        "mult": 1,
        "digits": 0,
        "actual": 303.0,
        "forecast": 200.0,
        "previous": 270.0,
        "revised": None,
    },
    {
        "t": BASE + 15 * 86400 + 10 * 3600,  # impact 2: không vào recent/upcoming
        "country": "US",
        "code": "ism-manufacturing-pmi",
        "name": "ISM Manufacturing PMI",
        "impact": 2,
        "unit": 0,
        "mult": 0,
        "digits": 1,
        "actual": 50.3,
        "forecast": 48.5,
        "previous": 47.8,
        "revised": None,
    },
    {
        "t": AS_OF_FULL + 3 * 86400,  # tương lai với as_of: vào upcoming
        "country": "US",
        "code": "consumer-price-index-yy",
        "name": "CPI YoY",
        "impact": 3,
        "unit": 1,
        "mult": 0,
        "digits": 1,
        "actual": None,
        "forecast": 3.1,
        "previous": 3.2,
        "revised": None,
    },
    {
        "t": BASE - 40 * 86400,  # quá cũ: không vào recent
        "country": "US",
        "code": "nonfarm-payrolls",
        "name": "Nonfarm Payrolls",
        "impact": 3,
        "unit": 4,
        "mult": 1,
        "digits": 0,
        "actual": 200.0,
        "forecast": 190.0,
        "previous": 180.0,
        "revised": None,
    },
]

NEWS = [
    {
        "id": "tin-thu",
        "from": "2024-01-12T00:00Z",
        "to": "2024-01-13T00:00Z",
        "reveal": "2024-01-12T06:00Z",
        "title": "Tin đã kiểm nguồn gần thời điểm phân tích (kể cả diễn biến giá về sau)",
        "flash": "Tin thử vừa được công bố.",
        "sources": ["https://example.com/tin-thu"],
    },
    {
        "id": "tin-cong-bo-sau-at",
        "from": "2024-01-04T00:00Z",
        "to": "2024-01-04T22:00Z",
        "reveal": "2024-01-05T10:00Z",  # sau `at` (04:00) nhưng trước as_of mới nhất
        "title": "Tin công bố sau thời điểm phân tích",
        "flash": "Tin này chưa ra công chúng tại thời điểm phân tích.",
        "sources": ["https://example.com/tin-cong-bo-sau-at"],
    },
]

MACRO = {
    "DFII10": [["2023-12-01", 2.0 + 0.02 * i] for i in range(25)],  # tăng 0,4 -> "up"
    "DTWEXBGS": [["2023-12-01", 105.0] for _ in range(25)],  # phẳng
    "DFEDTARU": [["2023-11-01", 5.25], ["2023-12-15", 5.5]],  # đổi +0,25 gần đây
    "DGS10": [["2023-12-01", 4.2] for _ in range(25)],
    "SP500": [["2023-12-01", 4700.0 + i] for i in range(25)],
}


def _write_csv(path, rows, spread=0.2):
    lines = ["time,open,high,low,close,volume,spread"]
    lines += [f"{t},{o},{h},{low},{c},{v},{spread}" for t, o, h, low, c, v in rows]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def _rising(count, step_seconds, base_t, start, step):
    rows = []
    for i in range(count):
        c = round(start + step * i, 4)
        o = round(start + step * (i - 1), 4) if i > 0 else start
        rows.append((base_t + i * step_seconds, o, round(c + 0.5, 4), round(o - 0.5, 4), c, 100.0))
    return rows


@pytest.fixture()
def env(tmp_path, monkeypatch):
    # H1 tăng đều 400 nến; M15 tăng 500 nến đầu rồi giảm 300 nến (thử cắt tại at).
    _write_csv(tmp_path / "XAUUSD_H1.csv", _rising(400, 3600, BASE, 2000.0, 0.5))
    rows = _rising(500, 900, BASE, 2000.0, 0.5)
    rows += _rising(300, 900, BASE + 500 * 900, 2250.0, -0.8)
    _write_csv(tmp_path / "XAUUSD_M15.csv", rows)
    (tmp_path / "calendar.json").write_text(
        json.dumps(CALENDAR, ensure_ascii=False), encoding="utf-8"
    )
    (tmp_path / "events.json").write_text(json.dumps(NEWS, ensure_ascii=False), encoding="utf-8")
    (tmp_path / "macro.json").write_text(json.dumps(MACRO), encoding="utf-8")
    monkeypatch.setenv("MARKET_DATA_DIR", str(tmp_path))
    monkeypatch.setattr(context, "EVENTS_PATH", tmp_path / "events.json")
    market_data.clear_cache()
    yield tmp_path
    market_data.clear_cache()


EXPECTED_KEYS = {
    "timeframe",
    "as_of",
    "bars",
    "trend",
    "momentum",
    "volatility",
    "levels",
    "fibonacci",
    "pivots",
    "fundamental_score",
    "bias",
    "scenarios",
    "macro_auto",
    "recent",
    "upcoming",
    "lookback",
    "summary_vi",
    "disclaimer",
}


def test_response_structure(client, env):
    response = client.post("/api/analysis", json={"timeframe": "H1"})
    assert response.status_code == 200
    data = response.json()
    assert set(data) == EXPECTED_KEYS
    assert data["timeframe"] == "H1"
    assert data["as_of"] == "2024-01-17T16:00:00Z"  # lúc nến cuối đóng cửa
    # `bars`: tối đa 300 nến dùng để phân tích, kết thúc tại nến mới nhất.
    assert 0 < len(data["bars"]) <= 300
    assert data["bars"][-1]["t"] == int(datetime(2024, 1, 17, 15, tzinfo=timezone.utc).timestamp())
    assert set(data["bars"][0]) == {"t", "o", "h", "l", "c", "v"}
    assert set(data["trend"]) == {"H4", "H1", "M15"}
    assert set(data["momentum"]) == {"rsi", "macd_hist", "text"}
    assert set(data["volatility"]) == {"atr", "atr_pct", "text"}
    assert set(data["levels"]) == {"support", "resistance"}
    assert set(data["fibonacci"]) == {"direction", "high", "low", "levels"}
    assert set(data["pivots"]) == PIVOT_KEYS
    assert set(data["scenarios"]) == {"bull", "bear"}
    for side in ("bull", "bear"):
        assert set(data["scenarios"][side]) == {"trigger", "target", "invalidation", "text"}
    assert data["bias"] in {"tang", "giam", "trung_lap"}
    assert isinstance(data["recent"], list) and data["recent"]
    assert isinstance(data["upcoming"], list) and data["upcoming"]
    assert data["lookback"] is None  # at bỏ trống = mới nhất, không có 24 nến phía sau
    assert "không phải khuyến nghị đầu tư" in data["disclaimer"]
    assert "mô phỏng" not in data["summary_vi"].lower()


def test_macro_auto_computed_and_used_as_default(client, env):
    data = client.post("/api/analysis", json={"timeframe": "H1"}).json()
    macro = data["macro_auto"]
    assert macro["real_yield"]["dir"] == "up"
    assert macro["real_yield"]["change"] == 0.4
    assert macro["dxy"]["dir"] == "flat"
    assert macro["fed"]["dir"] == "hawkish"
    assert macro["fed"]["last_change"] == 0.25
    # Mặc định khi người dùng không gửi: real_yield up (-2) + fed hawkish (-2).
    assert data["fundamental_score"] == -4
    assert "lãi suất thực tăng" in data["summary_vi"]


def test_summary_numbers_vietnamese_and_fib_reference(client, env):
    """Số trong văn bản kiểu Việt Nam; Fibonacci là vùng tham chiếu, không phải điểm đảo chiều."""
    data = client.post("/api/analysis", json={"timeframe": "H1"}).json()
    summary = data["summary_vi"]
    assert "vùng tham chiếu, không phải điểm đảo chiều chắc chắn" in summary
    assert "nơi giá thường phản ứng" not in summary
    # Biên độ nến cố định 1,50 USD -> ATR(14) in ra "1,50", phần trăm in ra "0,07".
    assert "ATR(14) khoảng 1,50 USD (0,07% giá mỗi nến)" in data["volatility"]["text"]
    assert "RSI 100,0" in data["momentum"]["text"]


def test_macro_auto_reports_change_points(client, env):
    data = client.post("/api/analysis", json={"timeframe": "H1"}).json()
    macro = data["macro_auto"]
    assert macro["real_yield"]["change_points"] == 20
    assert macro["dxy"]["change_points"] == 20
    assert macro["real_yield"]["change"] == 0.4


def test_fundamentals_override_macro_auto(client, env):
    bull = client.post(
        "/api/analysis", json={"timeframe": "H1", "fundamentals": BULL_FUNDAMENTALS}
    ).json()
    bear = client.post(
        "/api/analysis", json={"timeframe": "H1", "fundamentals": BEAR_FUNDAMENTALS}
    ).json()
    assert bull["fundamental_score"] == 10
    assert bear["fundamental_score"] == -8
    assert bull["bias"] != bear["bias"]


def test_at_limits_candles_and_enables_lookback(client, env):
    data = client.post("/api/analysis", json={"timeframe": "H1", "at": AT_100H}).json()
    assert data["as_of"] == "2024-01-05T04:00:00Z"
    # Nến cuối phải đã đóng tại `at`; nến đang chạy chứa giá tương lai.
    assert data["bars"][-1]["t"] + 3600 == AT_100H
    assert data["lookback"] is not None
    lookback = data["lookback"]
    assert set(lookback) == {"side", "bar", "t", "trigger", "extreme", "move", "text"}
    assert lookback["side"] in {"bull", "bear"}
    assert lookback["bar"] and 1 <= lookback["bar"] <= 24
    assert lookback["text"]


def test_at_before_data_returns_503(client, env):
    response = client.post("/api/analysis", json={"timeframe": "H1", "at": BASE - 10 * 86400})
    assert response.status_code == 503


def test_recent_contains_impact3_and_news(client, env):
    data = client.post("/api/analysis", json={"timeframe": "H1"}).json()
    recent = data["recent"]
    kinds = {item["kind"] for item in recent}
    assert kinds == {"calendar", "news"}
    nfp = next(
        item for item in recent if item["kind"] == "calendar" and item["t"] == CALENDAR[0]["t"]
    )
    assert nfp["title"] == "Việc làm phi nông nghiệp (NFP)"
    assert nfp["actual"] == "303 nghìn"
    assert nfp["previous"] == "270 nghìn"
    assert "forecast" not in nfp
    assert "surprise" not in nfp
    assert "gold_move" in nfp
    # Mục news hiện bằng câu flash (kèm trường gốc ở /api/context), không dùng title.
    news = next(
        item for item in recent if item["kind"] == "news" and item["t"] == _ts("2024-01-12T06:00Z")
    )
    assert news["title"] == "Tin thử vừa được công bố."
    assert news["url"] == NEWS[0]["sources"][0]
    # impact 2 và sự kiện quá cũ không được đưa vào recent.
    assert all(item["t"] != CALENDAR[1]["t"] and item["t"] != CALENDAR[3]["t"] for item in recent)
    times = [item["t"] for item in recent]
    assert times == sorted(times)


def test_recent_hides_news_revealed_after_at(client, env):
    """`at` ở quá khứ: recent chỉ lấy news có reveal <= at, không lộ sự kiện chưa công bố."""
    data = client.post("/api/analysis", json={"timeframe": "H1", "at": AT_100H}).json()
    recent = data["recent"]
    news = [item for item in recent if item["kind"] == "news"]
    # "tin-cong-bo-sau-at" có from (04/01) trong 7 ngày trước `at` nhưng reveal (10:00)
    # sau `at` (04:00) -> không được xuất hiện.
    assert all(item["title"] != "Tin công bố sau thời điểm phân tích" for item in news)
    assert all("chưa ra công chúng" not in item["title"] for item in news)


def test_upcoming_name_time_previous_only(client, env):
    """Sự kiện sắp tới chỉ có tên, giờ, kỳ trước — không có số dự báo của lịch MT5."""
    data = client.post("/api/analysis", json={"timeframe": "H1"}).json()
    upcoming = data["upcoming"]
    assert len(upcoming) == 1
    item = upcoming[0]
    assert set(item) == {"t", "title", "previous"}
    assert item["title"] == "CPI theo năm"
    assert item["previous"] == "3,2%"
    assert item["t"] == CALENDAR[2]["t"]


def test_analysis_response_has_no_forecast_keys(client, env):
    """Không phản hồi /api/analysis nào chứa khóa forecast/surprise hay chữ "theo lịch MT5"."""
    for payload in ({"timeframe": "H1"}, {"timeframe": "H1", "at": AT_100H}):
        data = client.post("/api/analysis", json=payload).json()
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


def _ts(iso: str) -> int:
    return int(datetime.fromisoformat(iso.replace("Z", "+00:00")).timestamp())


def test_old_payload_fields_are_ignored(client, env):
    # Frontend cũ vẫn gửi seed/source: pydantic bỏ qua trường thừa, không 422.
    response = client.post("/api/analysis", json={"timeframe": "H1", "seed": 3, "source": "real"})
    assert response.status_code == 200


def test_422_on_invalid_timeframe_and_at(client, env):
    assert client.post("/api/analysis", json={"timeframe": "X1"}).status_code == 422
    assert client.post("/api/analysis", json={"timeframe": "H1", "at": "abc"}).status_code == 422


def test_503_when_no_price_data(client, tmp_path, monkeypatch):
    empty = tmp_path / "trong"
    empty.mkdir()
    monkeypatch.setenv("MARKET_DATA_DIR", str(empty))
    market_data.clear_cache()
    try:
        response = client.post("/api/analysis", json={"timeframe": "H1"})
        assert response.status_code == 503
        assert "dữ liệu" in response.json()["detail"].lower()
    finally:
        market_data.clear_cache()


# ---------------------------------------------------------------------------
# Kiểm thử mức service cho các phần kỹ thuật giữ lại
# ---------------------------------------------------------------------------


def _linear_bars(count=120, start=2000.0, step=2.5, t0=1735689600):
    bars = []
    for i in range(count):
        close_px = round(start + step * i, 4)
        open_px = round(start + step * (i - 1), 4) if i > 0 else start
        bars.append(
            {
                "t": t0 + i * 3600,
                "o": open_px,
                "h": round(max(open_px, close_px) + 0.5, 4),
                "l": round(min(open_px, close_px) - 0.5, 4),
                "c": close_px,
                "v": 100.0,
            }
        )
    return bars


def _flat_bars(count=120, start=2000.0, amplitude=2.0, t0=1735689600):
    import math

    bars = []
    prev_close = start
    for i in range(count):
        close_px = round(start + amplitude * math.sin(i / 3.0), 4)
        bars.append(
            {
                "t": t0 + i * 3600,
                "o": prev_close,
                "h": round(max(prev_close, close_px) + 0.4, 4),
                "l": round(min(prev_close, close_px) - 0.4, 4),
                "c": close_px,
                "v": 100.0,
            }
        )
        prev_close = close_px
    return bars


def test_classify_trend_linear_and_flat():
    assert analysis_service.classify_trend(_linear_bars(120)) == "tang"
    assert analysis_service.classify_trend(_linear_bars(120, step=-2.5)) == "giam"
    assert analysis_service.classify_trend(_flat_bars(120)) == "di_ngang"
    assert analysis_service.classify_trend(_linear_bars(15)) == "di_ngang"


def test_aggregate_hand_computed():
    candles = [
        {"t": 0, "o": 1.0, "h": 2.0, "l": 0.5, "c": 1.5, "v": 10.0},
        {"t": 1, "o": 1.5, "h": 3.0, "l": 1.0, "c": 2.5, "v": 20.0},
        {"t": 2, "o": 2.5, "h": 2.6, "l": 2.0, "c": 2.2, "v": 30.0},
        {"t": 3, "o": 2.2, "h": 2.4, "l": 1.8, "c": 1.9, "v": 40.0},
        {"t": 4, "o": 1.9, "h": 2.0, "l": 1.5, "c": 1.7, "v": 50.0},
    ]
    result = analysis_service.aggregate(candles, 2)
    assert len(result) == 2
    assert result[0] == {"t": 0, "o": 1.0, "h": 3.0, "l": 0.5, "c": 2.5, "v": 30.0}
    assert result[1] == {"t": 2, "o": 2.5, "h": 2.6, "l": 1.8, "c": 1.9, "v": 70.0}
    assert analysis_service.aggregate(candles, 0) == candles


def test_score_fundamentals_ranges():
    assert analysis_service.score_fundamentals(BULL_FUNDAMENTALS)[0] == 10
    assert analysis_service.score_fundamentals(BEAR_FUNDAMENTALS)[0] == -8
    assert analysis_service.score_fundamentals(None)[0] == 0


def test_combine_bias_skips_khong_co():
    all_missing = {"H4": "khong_co", "H1": "khong_co", "M15": "khong_co"}
    assert analysis_service.combine_bias(all_missing, 0) == "trung_lap"
    assert analysis_service.combine_bias(all_missing, 10) == "tang"
    assert (
        analysis_service.combine_bias({"H4": "tang", "H1": "tang", "M15": "khong_co"}, 0) == "tang"
    )


def test_multi_timeframe_smaller_tf_without_lower_data_is_none():
    candles = _linear_bars(120)
    result = analysis_service.multi_timeframe("H1", candles)
    assert set(result) == {"H4", "H1", "M15"}
    assert result["H4"] and result["H1"]
    assert result["M15"] is None


def test_load_lower_timeframes_truncates_to_last_time(tmp_path, monkeypatch):
    base = 1735689600
    lines = ["time,open,high,low,close,volume"]
    for i in range(60):
        lines.append(f"{base + i * 900},2000,2005,1998,2002,100")
    (tmp_path / "XAUUSD_M15.csv").write_text("\n".join(lines) + "\n", encoding="utf-8")
    monkeypatch.setenv("MARKET_DATA_DIR", str(tmp_path))
    market_data.clear_cache()
    lower = analysis_service.load_lower_timeframes("H1", base + 20 * 900)
    assert set(lower) == {"M15"}
    times = [bar["t"] for bar in lower["M15"]]
    assert len(times) == 20
    assert max(times) + 900 == base + 20 * 900
    market_data.clear_cache()


def test_macro_auto_flat_and_old_fed_change(tmp_path, monkeypatch):
    macro = {
        "DFII10": [["2024-01-01", 2.0], ["2024-01-02", 2.02]],  # đổi 0,02 -> phẳng
        "DTWEXBGS": [["2024-01-01", 105.0], ["2024-01-02", 105.3]],
        "DFEDTARU": [["2023-01-05", 4.5], ["2023-01-06", 4.75]],  # đổi từ rất lâu
    }
    (tmp_path / "macro.json").write_text(json.dumps(macro), encoding="utf-8")
    monkeypatch.setenv("MARKET_DATA_DIR", str(tmp_path))
    market_data.clear_cache()
    macro_auto = analysis_service.build_macro_auto("2024-01-05")
    assert macro_auto["real_yield"]["dir"] == "flat"
    assert macro_auto["dxy"]["dir"] == "flat"
    assert macro_auto["fed"]["dir"] == "neutral"
    market_data.clear_cache()


def test_fundamentals_from_macro_maps_dirs():
    macro_auto = {
        "real_yield": {"dir": "down"},
        "dxy": {"dir": "up"},
        "fed": {"dir": "dovish"},
    }
    fundamentals = analysis_service.fundamentals_from_macro(macro_auto)
    assert fundamentals == {
        "real_yield": "down",
        "dxy": "up",
        "fed": "dovish",
        "geopolitics": "normal",
        "cb_buying": "normal",
    }


def test_analysis_ignores_every_price_after_at(client, env, tmp_path):
    """Đổi toàn bộ giá từ `at` trở đi thì báo cáo tại `at` không được đổi (trừ mục Nhìn lại)."""

    def report():
        market_data.clear_cache()
        data = client.post("/api/analysis", json={"timeframe": "H1", "at": AT_100H}).json()
        return {k: v for k, v in data.items() if k not in {"lookback", "recent"}}

    before = report()
    for name in ("M15", "H1", "H4", "D1"):
        path = next(iter(tmp_path.rglob(f"XAUUSD_{name}.csv")), None)
        if path is None:
            continue
        lines = path.read_text(encoding="utf-8").splitlines()
        changed = [lines[0]]
        for line in lines[1:]:
            cells = line.split(",")
            if int(cells[0]) >= AT_100H:
                cells[1:5] = ["900", "950", "850", "875"]
            changed.append(",".join(cells))
        path.write_text("\n".join(changed) + "\n", encoding="utf-8")
    assert report() == before
