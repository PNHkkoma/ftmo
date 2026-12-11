"""Kiểm thử service và route luyện tín hiệu (T8)."""

import pytest

from app.services import indicators, signals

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
}
ZONE_KEYS = {"from_index", "to_index", "price_low", "price_high"}
DEFINITION_SEEDS = [3, 17, 42, 99, 1234]


def _assert_candle_ok(bar):
    assert bar["h"] >= max(bar["o"], bar["c"]) - 1e-9
    assert bar["l"] <= min(bar["o"], bar["c"]) + 1e-9
    assert bar["h"] >= bar["l"]
    assert 1800.0 <= bar["l"] <= bar["h"] <= 4500.0
    assert bar["v"] >= 1
    assert isinstance(bar["t"], int)


def _assert_drill_shape(data):
    assert set(data.keys()) == DRILL_KEYS
    assert data["timeframe"] in ("M15", "H1", "H4", "D1")
    assert data["correct"] in {"buy", "sell", "stand_aside"}
    assert data["atr"] > 0
    assert data["explanation"]
    assert isinstance(data["checklist"], list) and data["checklist"]
    assert all(isinstance(x, str) and x for x in data["checklist"])
    assert data["signal_index"] == len(data["bars"]) - 1
    assert 30 <= len(data["future"]) <= 60
    for bar in data["bars"]:
        _assert_candle_ok(bar)
    for bar in data["future"]:
        _assert_candle_ok(bar)
    assert data["future"][0]["t"] > data["bars"][-1]["t"]
    times = [bar["t"] for bar in data["bars"]] + [bar["t"] for bar in data["future"]]
    assert times == sorted(times)
    zone = data["zone"]
    assert set(zone.keys()) == ZONE_KEYS
    assert 0 <= zone["from_index"] < zone["to_index"] == data["signal_index"]
    zone_bars = data["bars"][zone["from_index"] : zone["to_index"] + 1]
    assert zone["price_low"] == min(bar["l"] for bar in zone_bars)
    assert zone["price_high"] == max(bar["h"] for bar in zone_bars)
    assert zone["price_low"] <= zone["price_high"]


def test_types_endpoint(client):
    response = client.get("/api/signals/types")
    assert response.status_code == 200
    items = response.json()
    assert len(items) >= 10
    for item in items:
        assert set(item.keys()) == {"id", "name", "description", "bias"}
        assert item["bias"] in {"long", "short", "none"}
        assert item["name"] and item["description"]
    ids = [item["id"] for item in items]
    assert len(ids) == len(set(ids))
    assert ids == signals.signal_type_ids()


@pytest.mark.parametrize("seed", [3, 42])
@pytest.mark.parametrize("type_id", signals.signal_type_ids())
def test_drill_contract(client, type_id, seed):
    response = client.get(f"/api/signals/drill?type={type_id}&seed={seed}")
    assert response.status_code == 200
    data = response.json()
    assert data["type"] == type_id
    assert data["id"] == f"{type_id}-{seed}"
    _assert_drill_shape(data)


def test_drill_random_type(client):
    first = client.get("/api/signals/drill?type=random&seed=9").json()
    _assert_drill_shape(first)
    assert first["type"] in signals.signal_type_ids()
    second = client.get("/api/signals/drill?type=random&seed=9").json()
    assert first == second


@pytest.mark.parametrize("type_id", signals.signal_type_ids())
def test_deterministic_per_seed(type_id):
    first = signals.build_drill(type_id, 77)
    second = signals.build_drill(type_id, 77)
    assert first == second
    other = signals.build_drill(type_id, 78)
    assert other["bars"] != first["bars"]


def test_drill_unknown_type_422(client):
    response = client.get("/api/signals/drill?type=khong-ton-tai&seed=1")
    assert response.status_code == 422


def test_drill_bad_seed_422(client):
    response = client.get("/api/signals/drill?type=pinbar_support&seed=-1")
    assert response.status_code == 422
    response = client.get("/api/signals/drill?type=pinbar_support&seed=2147483648")
    assert response.status_code == 422


def _first_touch(future, entry, atr, direction):
    tp = entry + direction * 2.5 * atr
    sl = entry - direction * 1.5 * atr
    for bar in future:
        hit_tp = bar["h"] >= tp if direction > 0 else bar["l"] <= tp
        hit_sl = bar["l"] <= sl if direction > 0 else bar["h"] >= sl
        if hit_tp and hit_sl:
            return "sl"
        if hit_tp:
            return "tp"
        if hit_sl:
            return "sl"
    return "none"


def test_future_win_rate_reasonable():
    wins = losses = nones = 0
    for type_id in signals.signal_type_ids():
        for seed in range(1, 13):
            data = signals.build_drill(type_id, seed)
            if data["correct"] == "stand_aside":
                continue
            direction = 1 if data["correct"] == "buy" else -1
            outcome = _first_touch(
                data["future"], data["bars"][-1]["c"], data["atr"], direction
            )
            if outcome == "tp":
                wins += 1
            elif outcome == "sl":
                losses += 1
            else:
                nones += 1
    assert wins + losses + nones > 30
    assert wins >= 5
    assert losses >= 5
    assert 0.3 <= wins / (wins + losses) <= 0.8


@pytest.mark.parametrize("type_id", signals.signal_type_ids())
def test_correct_matches_bias(type_id):
    data = signals.build_drill(type_id, 11)
    bias = {item["id"]: item["bias"] for item in signals.list_signal_types()}[type_id]
    if bias == "long":
        assert data["correct"] == "buy"
    elif bias == "short":
        assert data["correct"] in {"sell", "stand_aside"}
    else:
        assert data["correct"] == "stand_aside"


@pytest.mark.parametrize("type_id", signals.signal_type_ids())
def test_explanation_filled(type_id):
    data = signals.build_drill(type_id, 5)
    assert "{" not in data["explanation"]
    assert "}" not in data["explanation"]


@pytest.mark.parametrize("seed", DEFINITION_SEEDS)
def test_definition_breakout_retest(seed):
    data = signals.build_drill("breakout_retest", seed)
    bars = data["bars"]
    level = max(bar["h"] for bar in bars[:-3])
    assert bars[-3]["c"] > level
    assert bars[-2]["l"] <= level
    assert bars[-1]["c"] > level
    assert max(bar["h"] for bar in bars[-6:-3]) < level
    assert data["correct"] == "buy"


@pytest.mark.parametrize("seed", DEFINITION_SEEDS)
def test_definition_pinbar_support(seed):
    data = signals.build_drill("pinbar_support", seed)
    bars = data["bars"]
    zone = data["zone"]
    zone_bars = bars[zone["from_index"] : zone["to_index"] + 1]
    support = min(bar["l"] for bar in zone_bars[:-1])
    sig = zone_bars[-1]
    body_low = min(sig["o"], sig["c"])
    range_ = sig["h"] - sig["l"]
    assert range_ > 0
    assert body_low - sig["l"] >= (2.0 / 3.0) * range_ - 1e-9
    assert sig["l"] < support
    assert sig["c"] > support
    assert sig["c"] > sig["o"]
    assert data["correct"] == "buy"


@pytest.mark.parametrize("seed", DEFINITION_SEEDS)
def test_definition_pinbar_resistance(seed):
    data = signals.build_drill("pinbar_resistance", seed)
    bars = data["bars"]
    zone = data["zone"]
    zone_bars = bars[zone["from_index"] : zone["to_index"] + 1]
    resistance = max(bar["h"] for bar in zone_bars[:-1])
    sig = zone_bars[-1]
    body_high = max(sig["o"], sig["c"])
    range_ = sig["h"] - sig["l"]
    assert range_ > 0
    assert sig["h"] - body_high >= (2.0 / 3.0) * range_ - 1e-9
    assert sig["h"] > resistance
    assert sig["c"] < resistance
    assert sig["c"] < sig["o"]
    assert data["correct"] == "sell"


@pytest.mark.parametrize("seed", DEFINITION_SEEDS)
def test_definition_rsi_bull_divergence(seed):
    data = signals.build_drill("rsi_bull_divergence", seed)
    bars = data["bars"]
    zone = data["zone"]
    lo, hi = zone["from_index"], zone["to_index"]
    mid = (lo + hi) // 2
    first = bars[lo : mid + 1]
    second = bars[mid + 1 : hi + 1]
    i1 = lo + min(range(len(first)), key=lambda idx: first[idx]["l"])
    i2 = mid + 1 + min(range(len(second)), key=lambda idx: second[idx]["l"])
    assert bars[i2]["l"] < bars[i1]["l"]
    rsi_values = indicators.rsi([bar["c"] for bar in bars], 14)
    assert rsi_values[i2] > rsi_values[i1] + 0.5
    assert data["correct"] == "buy"


@pytest.mark.parametrize("seed", DEFINITION_SEEDS)
def test_definition_rsi_bear_divergence(seed):
    data = signals.build_drill("rsi_bear_divergence", seed)
    bars = data["bars"]
    zone = data["zone"]
    lo, hi = zone["from_index"], zone["to_index"]
    mid = (lo + hi) // 2
    first = bars[lo : mid + 1]
    second = bars[mid + 1 : hi + 1]
    i1 = lo + max(range(len(first)), key=lambda idx: first[idx]["h"])
    i2 = mid + 1 + max(range(len(second)), key=lambda idx: second[idx]["h"])
    assert bars[i2]["h"] > bars[i1]["h"]
    rsi_values = indicators.rsi([bar["c"] for bar in bars], 14)
    assert rsi_values[i2] < rsi_values[i1] - 0.5
    assert data["correct"] == "sell"


@pytest.mark.parametrize("seed", DEFINITION_SEEDS)
def test_definition_ema_pullback_up(seed):
    data = signals.build_drill("ema_pullback_up", seed)
    bars = data["bars"]
    ema = indicators.ema([bar["c"] for bar in bars], 20)
    sig = bars[-1]
    assert ema[-1] > ema[-5]
    assert bars[-2]["l"] <= ema[-2] + 1e-9
    assert sig["c"] > ema[-1]
    assert sig["c"] > sig["o"]
    for idx in range(-6, -2):
        assert bars[idx]["c"] > ema[idx]
    assert data["correct"] == "buy"


@pytest.mark.parametrize("seed", DEFINITION_SEEDS)
def test_definition_ema_pullback_down(seed):
    data = signals.build_drill("ema_pullback_down", seed)
    bars = data["bars"]
    ema = indicators.ema([bar["c"] for bar in bars], 20)
    sig = bars[-1]
    assert ema[-1] < ema[-5]
    assert bars[-2]["h"] >= ema[-2] - 1e-9
    assert sig["c"] < ema[-1]
    assert sig["c"] < sig["o"]
    for idx in range(-6, -2):
        assert bars[idx]["c"] < ema[idx]
    assert data["correct"] == "sell"


@pytest.mark.parametrize("seed", DEFINITION_SEEDS)
def test_definition_macd_cross(seed):
    data = signals.build_drill("macd_cross", seed)
    bars = data["bars"]
    macd_line, signal_line, hist = indicators.macd([bar["c"] for bar in bars])
    sig = data["signal_index"]
    assert hist[sig] > 0
    assert macd_line[sig] > signal_line[sig]
    assert hist[sig - 1] <= 0
    zone = data["zone"]
    zone_hist = hist[zone["from_index"] : sig + 1]
    assert min(value for value in zone_hist if value is not None) < 0
    assert data["correct"] == "buy"


@pytest.mark.parametrize("seed", DEFINITION_SEEDS)
def test_definition_bollinger_squeeze_break(seed):
    data = signals.build_drill("bollinger_squeeze_break", seed)
    bars = data["bars"]
    upper, middle, lower = indicators.bollinger([bar["c"] for bar in bars], 20, 2.0)
    bandwidth = [
        (u - lw) / m
        for u, m, lw in zip(upper, middle, lower)
        if u is not None and m and lw is not None
    ]
    assert len(bandwidth) > 50
    current = bandwidth[-1]
    prior = bandwidth[-47:-22]
    assert current < 0.5 * (sum(prior) / len(prior))
    assert bars[-1]["c"] > upper[-1]
    assert data["correct"] == "buy"


@pytest.mark.parametrize("seed", DEFINITION_SEEDS)
def test_definition_false_breakout(seed):
    data = signals.build_drill("false_breakout", seed)
    bars = data["bars"]
    level = max(bar["h"] for bar in bars[:-2])
    trap = bars[-2]
    sig = bars[-1]
    assert trap["h"] > level
    assert trap["c"] < level
    assert sig["c"] < level
    depth = level - trap["c"]
    if data["correct"] == "sell":
        assert depth > 0.3 * data["atr"]
    else:
        assert data["correct"] == "stand_aside"
        assert depth <= 0.3 * data["atr"]


@pytest.mark.parametrize("seed", DEFINITION_SEEDS)
def test_definition_choppy_no_trade(seed):
    data = signals.build_drill("choppy_no_trade", seed)
    bars = data["bars"]
    zone = data["zone"]
    zone_bars = bars[zone["from_index"] : zone["to_index"] + 1]
    ema = indicators.ema([bar["c"] for bar in bars], 20)
    signs = [
        1 if bar["c"] > ema[zone["from_index"] + i] else -1
        for i, bar in enumerate(zone_bars)
    ]
    crossings = sum(1 for a, b in zip(signs, signs[1:]) if a != b)
    assert crossings >= 3
    net = abs(zone_bars[-1]["c"] - zone_bars[0]["c"])
    range_ = max(bar["h"] for bar in zone_bars) - min(bar["l"] for bar in zone_bars)
    assert range_ > 0
    assert net <= 0.8 * range_ + 1e-9
    assert data["correct"] == "stand_aside"
