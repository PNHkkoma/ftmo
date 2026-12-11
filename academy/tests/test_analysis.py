import pytest

from app.services import analysis as analysis_service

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
    for value in data["trend"].values():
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
    for timeframe in ("H4", "H1", "M15"):
        assert data["trend"][timeframe] == "tang", data["trend"]
    assert data["bias"] == "tang"


def test_analysis_downtrend_is_giam(client):
    bars = _linear_bars(120, start=2400.0, step=-2.5)
    response = client.post("/api/analysis", json={"timeframe": "H1", "bars": bars})
    assert response.status_code == 200
    data = response.json()
    for timeframe in ("H4", "H1", "M15"):
        assert data["trend"][timeframe] == "giam", data["trend"]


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
