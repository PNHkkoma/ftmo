import pytest

from app.services import analysis as analysis_service
from app.services import market_data

TREND_VALUES = {"tang", "giam", "di_ngang"}
FIB_RATIOS = ("23.6", "38.2", "50.0", "61.8", "78.6")
PIVOT_KEYS = {"p", "r1", "s1", "r2", "s2", "r3", "s3"}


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


def test_analysis_response_structure(client):
    response = client.post("/api/analysis", json={"timeframe": "H1", "seed": 7})
    assert response.status_code == 200
    data = response.json()
    assert set(data) == {
        "timeframe",
        "trend",
        "momentum",
        "volatility",
        "levels",
        "fibonacci",
        "pivots",
        "fundamental_score",
        "bias",
        "scenarios",
        "summary_vi",
        "disclaimer",
    }
    assert data["timeframe"] == "H1"
    assert set(data["trend"]) == {"H4", "H1", "M15"}
    assert data["trend"]["M15"] == "khong_co"
    for value in (data["trend"]["H4"], data["trend"]["H1"]):
        assert value in TREND_VALUES
    assert set(data["momentum"]) == {"rsi", "macd_hist", "text"}
    assert isinstance(data["momentum"]["rsi"], float)
    assert isinstance(data["momentum"]["macd_hist"], float)
    assert isinstance(data["momentum"]["text"], str) and data["momentum"]["text"]
    assert set(data["volatility"]) == {"atr", "atr_pct", "text"}
    assert isinstance(data["volatility"]["atr"], float)
    assert isinstance(data["volatility"]["atr_pct"], float)
    assert isinstance(data["volatility"]["text"], str) and data["volatility"]["text"]
    assert set(data["levels"]) == {"support", "resistance"}
    assert len(data["levels"]["support"]) >= 1
    assert len(data["levels"]["resistance"]) >= 1
    for level in data["levels"]["support"] + data["levels"]["resistance"]:
        assert isinstance(level, float)
    fib = data["fibonacci"]
    assert set(fib) == {"direction", "high", "low", "levels"}
    assert fib["direction"] in {"up", "down"}
    assert set(fib["levels"]) == set(FIB_RATIOS)
    for value in fib["levels"].values():
        assert isinstance(value, float)
    assert set(data["pivots"]) == PIVOT_KEYS
    assert isinstance(data["fundamental_score"], int)
    assert -10 <= data["fundamental_score"] <= 10
    assert data["bias"] in {"tang", "giam", "trung_lap"}
    assert set(data["scenarios"]) == {"bull", "bear"}
    for side in ("bull", "bear"):
        scenario = data["scenarios"][side]
        assert set(scenario) == {"trigger", "target", "invalidation", "text"}
        for key in ("trigger", "target", "invalidation"):
            assert isinstance(scenario[key], float)
        assert isinstance(scenario["text"], str) and scenario["text"]
    assert data["scenarios"]["bull"]["trigger"] > data["scenarios"]["bull"]["invalidation"]
    assert data["scenarios"]["bear"]["trigger"] < data["scenarios"]["bear"]["invalidation"]
    words = data["summary_vi"].split()
    assert 120 <= len(words) <= 250
    assert "không phải khuyến nghị đầu tư" in data["disclaimer"]


def test_analysis_linear_uptrend_is_tang(client):
    bars = _linear_bars(120, start=2000.0, step=2.5)
    response = client.post("/api/analysis", json={"timeframe": "H1", "bars": bars})
    assert response.status_code == 200
    data = response.json()
    assert data["trend"]["H4"] == "tang", data["trend"]
    assert data["trend"]["H1"] == "tang", data["trend"]
    assert data["trend"]["M15"] == "khong_co", data["trend"]
    assert data["bias"] == "tang"


def test_analysis_downtrend_is_giam(client):
    bars = _linear_bars(120, start=2400.0, step=-2.5)
    response = client.post("/api/analysis", json={"timeframe": "H1", "bars": bars})
    assert response.status_code == 200
    data = response.json()
    assert data["trend"]["H4"] == "giam", data["trend"]
    assert data["trend"]["H1"] == "giam", data["trend"]
    assert data["trend"]["M15"] == "khong_co", data["trend"]


def test_analysis_bias_changes_with_fundamentals(client):
    bars = _linear_bars(120, start=2000.0, step=2.5)
    bull = client.post(
        "/api/analysis",
        json={"timeframe": "H1", "bars": bars, "fundamentals": BULL_FUNDAMENTALS},
    ).json()
    bear = client.post(
        "/api/analysis",
        json={"timeframe": "H1", "bars": bars, "fundamentals": BEAR_FUNDAMENTALS},
    ).json()
    assert bull["fundamental_score"] == 10
    assert bear["fundamental_score"] == -8
    assert bull["bias"] == "tang"
    assert bear["bias"] == "trung_lap"
    assert bull["bias"] != bear["bias"]


def test_analysis_422_on_invalid_body(client):
    bad_bodies = [
        {"timeframe": "X1"},
        {"timeframe": "h1"},
        {"timeframe": None},
        {"seed": -1},
        {"seed": 2147483648},
        {"bars": "khong phai danh sach"},
        {"bars": []},
        {"bars": [{"t": 1}]},
        {"bars": [{"t": 1, "o": 2, "h": 1, "l": 0, "c": 1}]},
        {"bars": [{"t": 1, "o": -2, "h": 1, "l": -3, "c": -1}]},
        {"bars": _linear_bars(10)},
        {"fundamentals": {"fed": "bom"}},
        {"fundamentals": {"dxy": 1}},
    ]
    for body in bad_bodies:
        response = client.post("/api/analysis", json=body)
        assert response.status_code == 422, body


def test_analysis_accepts_min_and_max_bar_limits(client):
    assert client.post("/api/analysis", json={"bars": _linear_bars(40)}).status_code == 200
    assert client.post("/api/analysis", json={"bars": _linear_bars(2001)}).status_code == 422


def test_analysis_deterministic_for_same_seed(client):
    body = {"timeframe": "H1", "seed": 123}
    first = client.post("/api/analysis", json=body).json()
    second = client.post("/api/analysis", json=body).json()
    assert first == second


@pytest.mark.parametrize(
    "seed",
    [1, 7, 999, 424242],
)
@pytest.mark.parametrize(
    "fundamentals",
    [None, BULL_FUNDAMENTALS, BEAR_FUNDAMENTALS],
)
def test_analysis_summary_word_count_various_inputs(client, seed, fundamentals):
    body = {"timeframe": "H1", "seed": seed}
    if fundamentals is not None:
        body["fundamentals"] = fundamentals
    data = client.post("/api/analysis", json=body).json()
    words = data["summary_vi"].split()
    assert 120 <= len(words) <= 250


def test_analysis_summary_word_count_minimal_bars(client):
    data = client.post(
        "/api/analysis", json={"timeframe": "M15", "bars": _flat_bars(40)}
    ).json()
    words = data["summary_vi"].split()
    assert 120 <= len(words) <= 250


def test_classify_trend_flat_series_is_di_ngang():
    bars = _flat_bars(120)
    assert analysis_service.classify_trend(bars) == "di_ngang"


def test_classify_trend_short_series_is_di_ngang():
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
    assert analysis_service.aggregate(candles, 4)[0]["h"] == 3.0


def test_score_fundamentals_ranges():
    assert analysis_service.score_fundamentals(BULL_FUNDAMENTALS)[0] == 10
    assert analysis_service.score_fundamentals(BEAR_FUNDAMENTALS)[0] == -8
    assert analysis_service.score_fundamentals(None)[0] == 0
    score, supportive, pressure = analysis_service.score_fundamentals({"dxy": "down"})
    assert score == 2 and supportive and not pressure


def test_multi_timeframe_smaller_tf_without_lower_data_is_none():
    candles = _linear_bars(120)
    result = analysis_service.multi_timeframe("H1", candles)
    assert set(result) == {"H4", "H1", "M15"}
    assert result["H4"] and result["H1"]
    assert result["M15"] is None
    full = analysis_service.multi_timeframe("M15", candles)
    assert all(full[key] for key in ("H4", "H1", "M15"))


def test_multi_timeframe_uses_lower_data_when_given():
    candles = _linear_bars(120)
    lower_m15 = _linear_bars(120, t0=0)
    result = analysis_service.multi_timeframe("H1", candles, {"M15": lower_m15})
    assert result["M15"] == lower_m15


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
    assert len(times) == 21
    assert max(times) <= base + 20 * 900
    assert analysis_service.load_lower_timeframes("M15", base + 59 * 900) == {}
    market_data.clear_cache()


def test_combine_bias_skips_khong_co():
    all_missing = {"H4": "khong_co", "H1": "khong_co", "M15": "khong_co"}
    assert analysis_service.combine_bias(all_missing, 0) == "trung_lap"
    assert analysis_service.combine_bias(all_missing, 10) == "tang"
    assert analysis_service.combine_bias(all_missing, -10) == "giam"
    assert (
        analysis_service.combine_bias(
            {"H4": "tang", "H1": "tang", "M15": "khong_co"}, 0
        )
        == "tang"
    )
    assert (
        analysis_service.combine_bias(
            {"H4": "giam", "H1": "giam", "M15": "khong_co"}, -4
        )
        == "giam"
    )


def test_analysis_sim_h1_marks_smaller_tf_khong_co(client):
    data = client.post("/api/analysis", json={"timeframe": "H1", "seed": 11}).json()
    assert data["trend"]["M15"] == "khong_co"
    for value in (data["trend"]["H4"], data["trend"]["H1"]):
        assert value in TREND_VALUES
    assert "M15 chưa có dữ liệu riêng" in data["summary_vi"]
    assert "không phải khuyến nghị đầu tư" in data["disclaimer"]


def test_analysis_sim_smallest_timeframe_has_full_multi_tf(client):
    data = client.post("/api/analysis", json={"timeframe": "M15", "seed": 3}).json()
    assert "khong_co" not in data["trend"].values()
    for value in data["trend"].values():
        assert value in TREND_VALUES


def test_analysis_sim_d1_all_smaller_tfs_khong_co(client):
    data = client.post("/api/analysis", json={"timeframe": "D1", "seed": 3}).json()
    assert set(data["trend"].values()) == {"khong_co"}
    assert "Chưa có dữ liệu đa khung" in data["summary_vi"]
    assert data["bias"] in {"tang", "giam", "trung_lap"}


def test_analysis_user_bars_with_source_real_still_khong_co(client):
    bars = _linear_bars(120)
    data = client.post(
        "/api/analysis", json={"timeframe": "H1", "bars": bars, "source": "real"}
    ).json()
    assert data["trend"]["M15"] == "khong_co"
    assert data["trend"]["H4"] == "tang"
    assert data["trend"]["H1"] == "tang"


def _rising_csv_lines(count, step_seconds, start_t, start_price, step_price):
    lines = ["time,open,high,low,close,volume"]
    for i in range(count):
        c = round(start_price + step_price * i, 4)
        o = round(start_price + step_price * (i - 1), 4) if i > 0 else start_price
        lines.append(
            f"{start_t + i * step_seconds},{o},{round(max(o, c) + 0.5, 4)},"
            f"{round(min(o, c) - 0.5, 4)},{c},100"
        )
    return lines


def test_api_analysis_real_loads_each_smaller_timeframe_csv(tmp_path, monkeypatch, client):
    base = 1735689600
    last_h1_t = base + 199 * 3600
    h1_lines = _rising_csv_lines(200, 3600, base, 2000.0, 1.0)
    (tmp_path / "XAUUSD_H1.csv").write_text("\n".join(h1_lines) + "\n", encoding="utf-8")
    m15_lines = _rising_csv_lines(797, 900, base, 2000.0, 0.25)
    o = 2199.0
    for i in range(120):
        c = round(o - 1.0, 4)
        t = last_h1_t + (i + 1) * 900
        m15_lines.append(f"{t},{o},{round(o + 0.5, 4)},{round(c - 0.5, 4)},{c},100")
        o = c
    (tmp_path / "XAUUSD_M15.csv").write_text("\n".join(m15_lines) + "\n", encoding="utf-8")
    monkeypatch.setenv("MARKET_DATA_DIR", str(tmp_path))
    market_data.clear_cache()
    data = client.post(
        "/api/analysis", json={"timeframe": "H1", "seed": 1, "source": "real"}
    ).json()
    assert data["trend"]["H1"] == "tang"
    assert data["trend"]["H4"] == "tang"
    assert data["trend"]["M15"] == "tang"
    market_data.clear_cache()


def test_api_analysis_real_d1_uses_csv_for_all_lower_timeframes(
    tmp_path, monkeypatch, client
):
    base = 1735689600
    last_d1_t = base + 44 * 86400
    d1_lines = _rising_csv_lines(45, 86400, base, 2000.0, 2.0)
    (tmp_path / "XAUUSD_D1.csv").write_text("\n".join(d1_lines) + "\n", encoding="utf-8")
    for tf, seconds in (("H4", 14400), ("H1", 3600), ("M15", 900)):
        lines = ["time,open,high,low,close,volume"]
        for k in range(49, -1, -1):
            i = 49 - k
            t = last_d1_t - k * seconds
            c = round(2000.0 + 0.5 * i, 4)
            o = round(2000.0 + 0.5 * (i - 1), 4) if i > 0 else 2000.0
            lines.append(f"{t},{o},{round(c + 0.5, 4)},{round(o - 0.5, 4)},{c},100")
        (tmp_path / f"XAUUSD_{tf}.csv").write_text("\n".join(lines) + "\n", encoding="utf-8")
    monkeypatch.setenv("MARKET_DATA_DIR", str(tmp_path))
    market_data.clear_cache()
    data = client.post(
        "/api/analysis", json={"timeframe": "D1", "seed": 2, "source": "real"}
    ).json()
    assert data["trend"]["H4"] == "tang"
    assert data["trend"]["H1"] == "tang"
    assert data["trend"]["M15"] == "tang"
    market_data.clear_cache()


def test_api_analysis_real_missing_lower_csv_is_khong_co(tmp_path, monkeypatch, client):
    base = 1735689600
    lines = _rising_csv_lines(60, 3600, base, 2000.0, 1.0)
    (tmp_path / "XAUUSD_H1.csv").write_text("\n".join(lines) + "\n", encoding="utf-8")
    monkeypatch.setenv("MARKET_DATA_DIR", str(tmp_path))
    market_data.clear_cache()
    data = client.post(
        "/api/analysis", json={"timeframe": "H1", "seed": 4, "source": "real"}
    ).json()
    assert data["trend"]["M15"] == "khong_co"
    assert data["trend"]["H4"] in TREND_VALUES
    assert data["trend"]["H1"] in TREND_VALUES
    assert "M15 chưa có dữ liệu riêng" in data["summary_vi"]
    market_data.clear_cache()


def test_analysis_frontend_payload_real_h1_has_real_m15_trend(
    tmp_path, monkeypatch, client
):
    base = 1735689600
    h1_lines = _rising_csv_lines(200, 3600, base, 2000.0, 1.0)
    (tmp_path / "XAUUSD_H1.csv").write_text("\n".join(h1_lines) + "\n", encoding="utf-8")
    m15_lines = _rising_csv_lines(797, 900, base, 2600.0, -0.5)
    (tmp_path / "XAUUSD_M15.csv").write_text("\n".join(m15_lines) + "\n", encoding="utf-8")
    monkeypatch.setenv("MARKET_DATA_DIR", str(tmp_path))
    market_data.clear_cache()
    payload = {
        "timeframe": "H1",
        "seed": 5,
        "source": "real",
        "fundamentals": BULL_FUNDAMENTALS,
    }
    data = client.post("/api/analysis", json=payload).json()
    assert data["trend"]["H1"] == "tang"
    assert data["trend"]["H4"] == "tang"
    assert data["trend"]["M15"] == "giam", (
        "M15 phải lấy từ CSV thật (đang giảm), không phải 'khong_co' hay gộp từ H1"
    )
    market_data.clear_cache()
