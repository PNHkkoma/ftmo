from app.services import indicators, market_data

TREND_KEYS = ("H4", "H1", "M15")
TREND_VI = {"tang": "tăng", "giam": "giảm", "di_ngang": "đi ngang"}
BIAS_VI = {"tang": "tăng", "giam": "giảm", "trung_lap": "trung lập"}
TF_SECONDS = {"M15": 900, "H1": 3600, "H4": 14400, "D1": 86400}
FIB_RATIOS = ("23.6", "38.2", "50.0", "61.8", "78.6")
HISTORY_BARS = 400
MIN_BARS = 40
MIN_TREND_BARS = 20
MAX_BARS = 2000
RISK_REMINDER = (
    "Quản lý rủi ro: giới hạn rủi ro 1–2% tài khoản mỗi lệnh, luôn đặt điểm cắt lỗ "
    "trước khi vào lệnh."
)
DISCLAIMER = (
    "Báo cáo chỉ mang tính giáo dục, không phải khuyến nghị đầu tư. Dữ liệu có thể là mô "
    "phỏng; hãy kiểm chứng bằng nhiều nguồn trước khi ra quyết định giao dịch."
)


def _round(value, digits=2):
    if value is None:
        return None
    return round(float(value), digits)


def _last(values):
    for value in reversed(values):
        if value is not None:
            return value
    return None


def aggregate(candles, factor):
    if factor <= 1:
        return [dict(c) for c in candles]
    usable = len(candles) - (len(candles) % factor)
    out = []
    for start in range(0, usable, factor):
        chunk = candles[start : start + factor]
        out.append(
            {
                "t": chunk[0]["t"],
                "o": float(chunk[0]["o"]),
                "h": max(float(c["h"]) for c in chunk),
                "l": min(float(c["l"]) for c in chunk),
                "c": float(chunk[-1]["c"]),
                "v": sum(float(c.get("v") or 0.0) for c in chunk),
            }
        )
    return out


def multi_timeframe(timeframe, candles, lower=None):
    if timeframe not in TF_SECONDS:
        raise ValueError(f"Khung thời gian không hỗ trợ: {timeframe}")
    base = TF_SECONDS[timeframe]
    result = {}
    for key in TREND_KEYS:
        target = TF_SECONDS[key]
        if target > base:
            result[key] = aggregate(candles, target // base)
        elif target == base:
            result[key] = [dict(c) for c in candles]
        else:
            result[key] = (lower or {}).get(key)
    return result


def load_lower_timeframes(timeframe, last_t):
    lower = {}
    for key in TREND_KEYS:
        if TF_SECONDS[key] >= TF_SECONDS[timeframe]:
            continue
        rows = market_data.real_rows(key)
        if not rows:
            continue
        usable = [row for row in rows if row[0] <= last_t]
        if len(usable) < MIN_TREND_BARS:
            continue
        lower[key] = [
            {
                "t": int(row[0]),
                "o": float(row[1]),
                "h": float(row[2]),
                "l": float(row[3]),
                "c": float(row[4]),
                "v": float(row[5]),
            }
            for row in usable[-HISTORY_BARS:]
        ]
    return lower


def classify_trend(candles):
    n = len(candles)
    if n < 20:
        return "di_ngang"
    closes = [float(c["c"]) for c in candles]
    price = closes[-1]
    if price <= 0:
        return "di_ngang"
    ema20 = indicators.ema(closes, 20)
    ema50 = indicators.ema(closes, 50)
    ema200 = indicators.ema(closes, 200)
    e20 = _last(ema20)
    e50 = _last(ema50)
    e200 = _last(ema200)
    score = 0
    if e20 is not None and e50 is not None:
        diff = (e20 - e50) / price
        if diff > 0.0008:
            score += 1
        elif diff < -0.0008:
            score -= 1
    if e200 is not None:
        if price > e200 * 1.001:
            score += 1
        elif price < e200 * 0.999:
            score -= 1
        if e50 is not None:
            diff50 = (e50 - e200) / price
            if diff50 > 0.0008:
                score += 1
            elif diff50 < -0.0008:
                score -= 1
    filled = [i for i, v in enumerate(ema20) if v is not None]
    if len(filled) >= 2:
        i_now = filled[-1]
        i_then = filled[max(0, len(filled) - 11)]
        if i_now > i_then:
            slope = (ema20[i_now] - ema20[i_then]) / price
            if slope > 0.0015:
                score += 1
            elif slope < -0.0015:
                score -= 1
    highs = [float(c["h"]) for c in candles]
    lows = [float(c["l"]) for c in candles]
    window = min(10, n // 2)
    recent_high = max(highs[-window:])
    prior_high = max(highs[-2 * window : -window])
    recent_low = min(lows[-window:])
    prior_low = min(lows[-2 * window : -window])
    if recent_high > prior_high and recent_low > prior_low:
        score += 1
    elif recent_high < prior_high and recent_low < prior_low:
        score -= 1
    if score >= 2:
        return "tang"
    if score <= -2:
        return "giam"
    return "di_ngang"


def analyze_momentum(candles):
    closes = [float(c["c"]) for c in candles]
    rsi_series = indicators.rsi(closes, 14)
    rsi_value = _last(rsi_series)
    _, _, hist = indicators.macd(closes)
    hist_value = _last(hist)
    rsi_out = _round(rsi_value, 1) if rsi_value is not None else 50.0
    hist_out = _round(hist_value) if hist_value is not None else 0.0
    parts = []
    if rsi_value is None:
        parts.append("chưa đủ dữ liệu RSI để đánh giá động lượng")
    elif rsi_value >= 70:
        parts.append(f"RSI {rsi_out:.1f} vào vùng quá mua, cẩn thận điều chỉnh ngắn hạn")
    elif rsi_value >= 55:
        parts.append(f"RSI {rsi_out:.1f}: phe mua đang kiểm soát, động lượng nghiêng tăng")
    elif rsi_value <= 30:
        parts.append(f"RSI {rsi_out:.1f} vào vùng quá bán, có thể phản ứng kỹ thuật")
    elif rsi_value <= 45:
        parts.append(f"RSI {rsi_out:.1f}: phe bán đang ép giá, động lượng nghiêng giảm")
    else:
        parts.append(f"RSI {rsi_out:.1f} ở vùng trung tính, hai phe cân bằng")
    if hist_value is None:
        parts.append("chưa đủ dữ liệu MACD")
    elif hist_value > 0:
        parts.append(f"MACD histogram dương ({hist_out:+.2f}), động lượng nghiêng tăng")
    elif hist_value < 0:
        parts.append(f"MACD histogram âm ({hist_out:+.2f}), động lượng nghiêng giảm")
    else:
        parts.append("MACD histogram bằng 0, động lượng hai phía cân bằng")
    return {"rsi": rsi_out, "macd_hist": hist_out, "text": "; ".join(parts) + "."}


def analyze_volatility(candles):
    atr_series = indicators.atr(candles, 14)
    atr_value = _last(atr_series)
    if atr_value is None or not candles:
        return {
            "atr": 0.0,
            "atr_pct": 0.0,
            "text": "Chưa đủ dữ liệu để đo biến động, hãy cung cấp ít nhất 15 nến.",
        }
    close = float(candles[-1]["c"])
    if close <= 0:
        return {"atr": _round(atr_value), "atr_pct": 0.0, "text": "Giá gần nhất không hợp lệ."}
    pct = atr_value / close * 100
    if pct < 0.2:
        level = "thấp"
        note = "có thể đang tích lũy trước một nhịp mở rộng"
    elif pct < 0.5:
        level = "trung bình"
        note = "nên đặt cắt lỗ theo khoảng 1.5 lần ATR"
    elif pct < 1.0:
        level = "cao"
        note = "nên nới cắt lỗ và giảm khối lượng lệnh"
    else:
        level = "rất cao"
        note = "rủi ro trượt giá lớn, ưu tiên vào lệnh rất nhỏ"
    text = (
        f"ATR(14) khoảng {_round(atr_value)} USD ({pct:.2f}% giá mỗi nến), "
        f"mức biến động {level}; {note}."
    )
    return {"atr": _round(atr_value), "atr_pct": _round(pct), "text": text}


def _cluster(values, tolerance):
    ordered = sorted(values)
    clusters = []
    for value in ordered:
        if clusters and value - clusters[-1][-1] <= tolerance:
            clusters[-1].append(value)
        else:
            clusters.append([value])
    return [sum(group) / len(group) for group in clusters]


def find_levels(candles):
    close = float(candles[-1]["c"])
    atr_series = indicators.atr(candles, 14)
    atr_value = _last(atr_series) or close * 0.005
    tolerance = max(atr_value * 0.5, close * 0.0012)
    swing_highs, swing_lows = indicators.swing_points(candles, lookback=5)
    candidates = [float(candles[i]["h"]) for i in swing_highs]
    candidates.extend(float(candles[i]["l"]) for i in swing_lows)
    pivot = indicators.pivots(candles)
    candidates.extend(float(v) for v in pivot.values())
    recent = candles[-120:] if len(candles) > 120 else candles
    candidates.append(max(float(c["h"]) for c in recent))
    candidates.append(min(float(c["l"]) for c in recent))
    clustered = _cluster(candidates, tolerance)
    raw_supports = [lv for lv in clustered if lv < close - tolerance * 0.2]
    raw_resistances = [lv for lv in clustered if lv >= close - tolerance * 0.2]
    supports = sorted({round(lv, 2) for lv in raw_supports}, reverse=True)[:3]
    resistances = sorted({round(lv, 2) for lv in raw_resistances})[:3]
    if not supports:
        supports = [_round(close - atr_value)]
    if not resistances:
        resistances = [_round(close + atr_value)]
    return {"support": supports, "resistance": resistances}


def analyze_fibonacci(candles):
    swing_highs, swing_lows = indicators.swing_points(candles, lookback=5)
    high = low = None
    direction = "up"
    if swing_highs and swing_lows:
        last_hi = max(swing_highs)
        last_lo = max(swing_lows)
        if last_hi >= last_lo:
            direction = "up"
            low = float(candles[last_lo]["l"])
            high = float(candles[last_hi]["h"])
        else:
            direction = "down"
            high = float(candles[last_hi]["h"])
            low = float(candles[last_lo]["l"])
    if high is None or low is None or high <= low:
        recent = candles[-90:] if len(candles) > 90 else candles
        high = max(float(c["h"]) for c in recent)
        low = min(float(c["l"]) for c in recent)
        direction = "up" if float(candles[-1]["c"]) >= float(candles[0]["c"]) else "down"
    diff = high - low
    levels = {}
    for ratio in FIB_RATIOS:
        value = float(ratio) / 100.0
        if direction == "up":
            levels[ratio] = _round(high - diff * value)
        else:
            levels[ratio] = _round(low + diff * value)
    return {"direction": direction, "high": _round(high), "low": _round(low), "levels": levels}


def score_fundamentals(fundamentals):
    items = fundamentals or {}
    score = 0
    supportive = []
    pressure = []
    real = items.get("real_yield")
    if real == "down":
        score += 2
        supportive.append("lãi suất thực giảm")
    elif real == "up":
        score -= 2
        pressure.append("lãi suất thực tăng")
    dxy = items.get("dxy")
    if dxy == "down":
        score += 2
        supportive.append("DXY suy yếu")
    elif dxy == "up":
        score -= 2
        pressure.append("DXY tăng")
    fed = items.get("fed")
    if fed == "dovish":
        score += 2
        supportive.append("Fed bồ câu")
    elif fed == "hawkish":
        score -= 2
        pressure.append("Fed diều hâu")
    if items.get("geopolitics") == "high":
        score += 2
        supportive.append("rủi ro địa chính trị cao")
    cb = items.get("cb_buying")
    if cb == "strong":
        score += 2
        supportive.append("NHTW mua vàng mạnh")
    elif cb == "weak":
        score -= 2
        pressure.append("NHTW mua vàng yếu")
    return max(-10, min(10, score)), supportive, pressure


def fundamental_label(score):
    if score >= 5:
        return "rất hỗ trợ giá vàng"
    if score >= 2:
        return "nghiêng về hỗ trợ giá vàng"
    if score >= -1:
        return "gần như trung tính với giá vàng"
    if score >= -4:
        return "tạo áp lực giảm cho giá vàng"
    return "rất bất lợi cho giá vàng"


def combine_bias(trend, fundamental_score):
    tech = 0
    for key in TREND_KEYS:
        if trend[key] == "tang":
            tech += 1
        elif trend[key] == "giam":
            tech -= 1
    total = tech + fundamental_score / 5.0
    if total >= 1.5:
        return "tang"
    if total <= -1.5:
        return "giam"
    return "trung_lap"


def build_scenarios(timeframe, candles, supports, resistances, atr_value):
    close = float(candles[-1]["c"])
    atr_value = atr_value or close * 0.005
    above = [r for r in resistances if r > close + 0.1 * atr_value]
    below = [s for s in supports if s < close - 0.1 * atr_value]
    resistance = above[0] if above else close + atr_value
    support = below[0] if below else close - atr_value
    bull_trigger = resistance
    farther_res = [r for r in above if r > bull_trigger + 0.5 * atr_value]
    bull_target = farther_res[0] if farther_res else bull_trigger + 1.5 * atr_value
    if support < bull_trigger - 0.25 * atr_value:
        bull_invalidation = support
    else:
        bull_invalidation = bull_trigger - 1.5 * atr_value
    bear_trigger = support
    farther_sup = [s for s in below if s < bear_trigger - 0.5 * atr_value]
    bear_target = farther_sup[0] if farther_sup else bear_trigger - 1.5 * atr_value
    if resistance > bear_trigger + 0.25 * atr_value:
        bear_invalidation = resistance
    else:
        bear_invalidation = bear_trigger + 1.5 * atr_value
    bull_text = (
        f"Kịch bản tăng xác nhận khi một nến khung {timeframe} đóng trên {bull_trigger:g} USD "
        f"(vượt kháng cự gần nhất); mục tiêu tiếp theo quanh {bull_target:g} USD. Kịch bản vô "
        f"hiệu hóa nếu giá đóng dưới {bull_invalidation:g} USD — khi đó dừng luận điểm tăng, "
        "không bắt đáy vội."
    )
    bear_text = (
        f"Kịch bản giảm xác nhận khi giá thủng {bear_trigger:g} USD (mất hỗ trợ gần nhất) và "
        f"hướng tới mục tiêu quanh {bear_target:g} USD. Kịch bản vô hiệu hóa nếu giá lấy lại "
        f"{bear_invalidation:g} USD — khi đó xem lại luận điểm giảm trước khi bán theo."
    )
    return {
        "bull": {
            "trigger": _round(bull_trigger),
            "target": _round(bull_target),
            "invalidation": _round(bull_invalidation),
            "text": bull_text,
        },
        "bear": {
            "trigger": _round(bear_trigger),
            "target": _round(bear_target),
            "invalidation": _round(bear_invalidation),
            "text": bear_text,
        },
    }


def _levels_text(levels):
    supports = levels["support"]
    resistances = levels["resistance"]
    sup = ", ".join(f"{s:g}" for s in supports[:3]) if supports else ""
    res = ", ".join(f"{r:g}" for r in resistances[:3]) if resistances else ""
    if sup and res:
        return (
            f"Hỗ trợ: {sup} USD; kháng cự: {res} USD, "
            "là các vùng giá đã phản ứng nhiều lần."
        )
    if res:
        return f"Chưa có hỗ trợ rõ ràng, kháng cự gần nhất ở {res} USD."
    if sup:
        return f"Hỗ trợ gần nhất ở {sup} USD, phía trên chưa có kháng cự rõ ràng."
    return "Chưa xác định được vùng hỗ trợ hay kháng cự rõ ràng."


def _fib_text(fib):
    direction = "tăng" if fib["direction"] == "up" else "giảm"
    lv = fib["levels"]
    return (
        f"Fibonacci sóng {direction} gần nhất ({fib['low']:g}–{fib['high']:g} USD): "
        f"vùng 50–61.8% quanh {lv['50.0']:g}–{lv['61.8']:g} USD, nơi giá thường phản ứng."
    )


def _fund_text(score, supportive, pressure):
    label = fundamental_label(score)
    if supportive and pressure:
        detail = f"hỗ trợ: {', '.join(supportive)}; áp lực: {', '.join(pressure)}"
    elif supportive:
        detail = f"hỗ trợ: {', '.join(supportive)}"
    elif pressure:
        detail = f"áp lực: {', '.join(pressure)}"
    else:
        detail = "người dùng chưa chọn yếu tố cơ bản nổi bật nào"
    return f"Điểm cơ bản {score}/10, {label} ({detail})."


def build_summary(
    timeframe,
    trend,
    momentum,
    volatility,
    levels,
    fib,
    fund_score,
    supportive,
    pressure,
    bias,
    scenarios,
):
    known = [(key, TREND_VI[trend[key]]) for key in TREND_KEYS if trend.get(key) in TREND_VI]
    missing = [key for key in TREND_KEYS if trend.get(key) == "khong_co"]
    if known:
        overview = (
            "Bức tranh đa khung: "
            + ", ".join(f"{key} {value}" for key, value in known)
            + f"; khung {timeframe} là trọng tâm phân tích."
        )
        if missing:
            overview += (
                f" Khung {', '.join(missing)} chưa có dữ liệu riêng nên được bỏ qua khi kết luận."
            )
    else:
        overview = (
            f"Chưa có dữ liệu đa khung H4, H1, M15 đủ để đánh giá; khung {timeframe} "
            "là trọng tâm phân tích."
        )
    parts = [
        overview,
        momentum["text"],
        volatility["text"],
        _levels_text(levels),
        _fib_text(fib),
        _fund_text(fund_score, supportive, pressure),
        (
            f"Kịch bản tăng kích hoạt khi nến đóng trên {scenarios['bull']['trigger']:g} USD "
            f"(mục tiêu {scenarios['bull']['target']:g}, vô hiệu dưới "
            f"{scenarios['bull']['invalidation']:g}); kịch bản giảm kích hoạt khi giá thủng "
            f"{scenarios['bear']['trigger']:g} USD (mục tiêu {scenarios['bear']['target']:g}, "
            f"vô hiệu trên {scenarios['bear']['invalidation']:g})."
        ),
        f"Tổng hợp kỹ thuật và cơ bản, thiên hướng hiện tại là {BIAS_VI[bias]}.",
        RISK_REMINDER,
    ]
    return " ".join(parts)


def analyze(timeframe, seed, bars=None, fundamentals=None, source="sim"):
    base_real = False
    if bars is None:
        if source == "real":
            loaded = market_data.load_history_with_source(
                timeframe, HISTORY_BARS, seed, source="real", window="latest"
            )
            if not loaded["simulated"] and len(loaded["bars"]) >= MIN_BARS:
                bars = loaded["bars"]
                base_real = True
        if bars is None:
            bars, _source_label, _simulated = market_data.load_history(
                timeframe, HISTORY_BARS, seed
            )
    candles = [
        {
            "t": int(b["t"]),
            "o": float(b["o"]),
            "h": float(b["h"]),
            "l": float(b["l"]),
            "c": float(b["c"]),
            "v": float(b.get("v") or 0.0),
        }
        for b in bars
    ]
    lower = load_lower_timeframes(timeframe, candles[-1]["t"]) if base_real else {}
    tf_map = multi_timeframe(timeframe, candles, lower)
    trend = {}
    for key in TREND_KEYS:
        tf_candles = tf_map.get(key)
        trend[key] = "khong_co" if tf_candles is None else classify_trend(tf_candles)
    momentum = analyze_momentum(candles)
    volatility = analyze_volatility(candles)
    levels = find_levels(candles)
    fib = analyze_fibonacci(candles)
    fund_score, supportive, pressure = score_fundamentals(fundamentals)
    bias = combine_bias(trend, fund_score)
    scenarios = build_scenarios(
        timeframe, candles, levels["support"], levels["resistance"], volatility["atr"]
    )
    pivots = {key: _round(value) for key, value in indicators.pivots(candles).items()}
    summary = build_summary(
        timeframe,
        trend,
        momentum,
        volatility,
        levels,
        fib,
        fund_score,
        supportive,
        pressure,
        bias,
        scenarios,
    )
    return {
        "timeframe": timeframe,
        "trend": trend,
        "momentum": momentum,
        "volatility": volatility,
        "levels": levels,
        "fibonacci": fib,
        "pivots": pivots,
        "fundamental_score": fund_score,
        "bias": bias,
        "scenarios": scenarios,
        "summary_vi": summary,
        "disclaimer": DISCLAIMER,
    }

