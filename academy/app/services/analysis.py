"""Phân tích kỹ thuật + cơ bản trên nến thật, chỉ dùng nến đã đóng tại `at`.

Đa khung M15/H1/H4/D1 đều cắt tại `at`. Thiếu dữ liệu thật thì báo
DataUnavailable (API trả 503); không còn dữ liệu mô phỏng ở bất kỳ đâu.
"""

import bisect
from datetime import datetime, timezone

from app.services import context, indicators, market_data

TREND_KEYS = ("H4", "H1", "M15")
TREND_VI = {"tang": "tăng", "giam": "giảm", "di_ngang": "đi ngang"}
BIAS_VI = {"tang": "tăng", "giam": "giảm", "trung_lap": "trung lập"}
TF_SECONDS = {"M15": 900, "H1": 3600, "H4": 14400, "D1": 86400}
FIB_RATIOS = ("23.6", "38.2", "50.0", "61.8", "78.6")
HISTORY_BARS = 400
# Số nến tối đa trả về trường `bars` để giao diện vẽ đúng thời điểm phân tích.
CHART_BARS = 300
MIN_BARS = 40
MIN_TREND_BARS = 20
MAX_BARS = 2000
DAY = 86400
RECENT_DAYS = 7
LOOKBACK_BARS = 24
# Ngưỡng "phẳng" cho macro tự động (hợp đồng THIET-KE-V2.md).
REAL_YIELD_FLAT = 0.05
DXY_FLAT = 0.5
MACRO_LOOKBACK_POINTS = 20
FED_CHANGE_DAYS = 180
RISK_REMINDER = (
    "Quản lý rủi ro: giới hạn rủi ro 1–2% tài khoản mỗi lệnh, luôn đặt điểm cắt lỗ "
    "trước khi vào lệnh."
)
DISCLAIMER = (
    "Báo cáo chỉ mang tính giáo dục, không phải khuyến nghị đầu tư. Số liệu tính từ "
    "giá thật XAU/USD; hãy kiểm chứng bằng nhiều nguồn trước khi ra quyết định giao dịch."
)


def _round(value, digits=2):
    if value is None:
        return None
    return round(float(value), digits)


def _vi(value, digits=2):
    """Số kiểu Việt Nam trong văn bản: dấu phẩy thập phân, dấu chấm ngăn nhóm nghìn."""
    text = f"{float(value):,.{digits}f}"
    return text.replace(",", "\x00").replace(".", ",").replace("\x00", ".")


def _vi_signed(value, digits=2):
    """Số kiểu Việt Nam kèm dấu: dương có dấu cộng, âm có dấu trừ."""
    if value > 0:
        return "+" + _vi(value, digits)
    return _vi(value, digits)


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


def load_lower_timeframes(timeframe, moment):
    """Khung nhỏ hơn cho đa khung; chỉ lấy nến đã đóng tại thời điểm moment."""
    lower = {}
    for key in TREND_KEYS:
        if TF_SECONDS[key] >= TF_SECONDS[timeframe]:
            continue
        rows = market_data.real_rows(key)
        if not rows:
            continue
        usable = rows[: _cut_at(rows, key, moment)]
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
        parts.append(f"RSI {_vi(rsi_out, 1)} vào vùng quá mua, cẩn thận điều chỉnh ngắn hạn")
    elif rsi_value >= 55:
        parts.append(f"RSI {_vi(rsi_out, 1)}: phe mua đang kiểm soát, động lượng nghiêng tăng")
    elif rsi_value <= 30:
        parts.append(f"RSI {_vi(rsi_out, 1)} vào vùng quá bán, có thể phản ứng kỹ thuật")
    elif rsi_value <= 45:
        parts.append(f"RSI {_vi(rsi_out, 1)}: phe bán đang ép giá, động lượng nghiêng giảm")
    else:
        parts.append(f"RSI {_vi(rsi_out, 1)} ở vùng trung tính, hai phe cân bằng")
    if hist_value is None:
        parts.append("chưa đủ dữ liệu MACD")
    elif hist_value > 0:
        parts.append(f"MACD histogram dương ({_vi_signed(hist_out)}), động lượng nghiêng tăng")
    elif hist_value < 0:
        parts.append(f"MACD histogram âm ({_vi_signed(hist_out)}), động lượng nghiêng giảm")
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
        f"ATR(14) khoảng {_vi(atr_value)} USD ({_vi(pct)}% giá mỗi nến), "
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
        f"Kịch bản tăng xác nhận khi một nến khung {timeframe} đóng trên {_vi(bull_trigger)} USD "
        f"(vượt kháng cự gần nhất); mục tiêu tiếp theo quanh {_vi(bull_target)} USD. Kịch bản vô "
        f"hiệu hóa nếu giá đóng dưới {_vi(bull_invalidation)} USD — khi đó dừng luận điểm tăng, "
        "không bắt đáy vội."
    )
    bear_text = (
        f"Kịch bản giảm xác nhận khi giá thủng {_vi(bear_trigger)} USD (mất hỗ trợ gần nhất) và "
        f"hướng tới mục tiêu quanh {_vi(bear_target)} USD. Kịch bản vô hiệu hóa nếu giá lấy lại "
        f"{_vi(bear_invalidation)} USD — khi đó xem lại luận điểm giảm trước khi bán theo."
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


# ---------------------------------------------------------------------------
# Vĩ mô tự động, tin gần đây / sắp tới, nhìn lại sau `at`
# ---------------------------------------------------------------------------


def _parse_day(text: str) -> datetime | None:
    try:
        return datetime.strptime(str(text), "%Y-%m-%d").replace(tzinfo=timezone.utc)
    except ValueError:
        return None


def _macro_dir_value(points, day: str, threshold: float) -> dict:
    """Số liệu gần nhất TRƯỚC ngày đó (số của ngày nào thường công bố ngày hôm sau)."""
    empty = {"dir": "flat", "value": None, "change": None, "date": None}
    if not points:
        return empty
    upto = [p for p in points if p[0] < day]
    if not upto:
        return empty
    value = float(upto[-1][1])
    if len(upto) > MACRO_LOOKBACK_POINTS:
        change = value - float(upto[-1 - MACRO_LOOKBACK_POINTS][1])
    else:
        change = None
    direction = "flat"
    if change is not None:
        if change > threshold:
            direction = "up"
        elif change < -threshold:
            direction = "down"
    return {
        "dir": direction,
        "value": round(value, 3),
        "change": round(change, 3) if change is not None else None,
        # Trường `change` tính so với 20 điểm số liệu trước đó.
        "change_points": MACRO_LOOKBACK_POINTS,
        "date": upto[-1][0],
    }


def _fed_stance(points, day: str) -> dict:
    """Lãi suất Fed: đổi trong 180 ngày gần nhất thì hawkish/dovish, không thì neutral."""
    empty = {"dir": "neutral", "rate": None, "last_change": None, "date": None}
    if not points:
        return empty
    upto = [p for p in points if p[0] <= day]
    if not upto:
        return empty
    date, rate = str(upto[-1][0]), float(upto[-1][1])
    change_day = None
    for point in reversed(upto):
        if float(point[1]) != rate:
            break
        change_day = str(point[0])
    last_change = None
    direction = "neutral"
    if change_day is not None:
        changed_at = _parse_day(change_day)
        now = _parse_day(day)
        recent = changed_at is not None and now is not None
        if recent and (now - changed_at).days <= FED_CHANGE_DAYS:
            previous = next((float(p[1]) for p in reversed(upto) if str(p[0]) < change_day), rate)
            last_change = round(rate - previous, 3)
            if last_change:
                direction = "hawkish" if last_change > 0 else "dovish"
    return {
        "dir": direction,
        "rate": round(rate, 3),
        "last_change": last_change,
        "date": date,
    }


def build_macro_auto(day: str) -> dict:
    """Đọc vĩ mô từ macro.json: lợi suất thực, USD, lãi suất Fed."""
    series = context.macro_series()
    return {
        "real_yield": _macro_dir_value(series.get("DFII10"), day, REAL_YIELD_FLAT),
        "dxy": _macro_dir_value(series.get("DTWEXBGS"), day, DXY_FLAT),
        "fed": _fed_stance(series.get("DFEDTARU"), day),
    }


def fundamentals_from_macro(macro_auto: dict) -> dict:
    """Biến macro tự động thành bộ yếu tố cơ bản mặc định khi người dùng không gửi."""
    return {
        "real_yield": macro_auto["real_yield"]["dir"],
        "dxy": macro_auto["dxy"]["dir"],
        "fed": macro_auto["fed"]["dir"],
        "geopolitics": "normal",
        "cb_buying": "normal",
    }


def build_recent(timeframe: str, t_at: int) -> list[dict]:
    """Tin trong 7 ngày trước `at`: lịch impact 3 (định dạng) + tin đã kiểm nguồn.

    Tin events.json chỉ hiện khi đã ra công chúng (reveal ≤ at) và hiện bằng câu
    flash — không dùng title vì title có thể kể cả diễn biến giá về sau.
    """
    t0 = t_at - RECENT_DAYS * DAY
    out = []
    for event in context.calendar_between(t0, t_at):
        if event.get("impact") == 3:
            item = context.calendar_item(event, timeframe)
            item["kind"] = "calendar"
            out.append(item)
    for news in context.news_items():
        reveal = context.iso_to_epoch(str(news.get("reveal") or news.get("to") or ""))
        if reveal is None or not t0 <= reveal <= t_at:
            continue
        out.append(
            {
                "kind": "news",
                "t": reveal,
                "title": str(news.get("flash") or news.get("title") or ""),
                "url": (news.get("sources") or [None])[0],
            }
        )
    out.sort(key=lambda item: item["t"])
    return out


def build_upcoming(t_at: int) -> list[dict]:
    """Lịch impact 3 trong 7 ngày sau `at`: chỉ tên, giờ, kỳ trước.

    Số "dự báo" trong lịch MT5 là ước tính của MetaQuotes, sai rất xa mức đồng
    thuận thị trường, nên không bao giờ hiện.
    """
    out = []
    for event in context.calendar_between(t_at + 1, t_at + RECENT_DAYS * DAY):
        if event.get("impact") != 3:
            continue
        out.append(
            {
                "t": event["t"],
                "title": context.event_title(event),
                "previous": context.format_previous(event),
            }
        )
    return out


def build_lookback(timeframe: str, rows: list[tuple], cut: int, scenarios: dict) -> dict | None:
    """Khi `at` cách nến cuối ≥ 24 nến: kịch bản nào kích hoạt trước trong 24 nến sau."""
    window = rows[cut : cut + LOOKBACK_BARS]
    if len(window) < LOOKBACK_BARS:
        return None
    bull = float(scenarios["bull"]["trigger"])
    bear = float(scenarios["bear"]["trigger"])
    for offset, row in enumerate(window, start=1):
        ts, close = int(row[0]), float(row[4])
        if close > bull:
            extreme = max(float(r[2]) for r in window[:offset])
            move = extreme - bull
            side_vi = "tăng"
        elif close < bear:
            extreme = min(float(r[3]) for r in window[:offset])
            move = extreme - bear
            side_vi = "giảm"
        else:
            continue
        side = "bull" if close > bull else "bear"
        return {
            "side": side,
            "bar": offset,
            "t": int(ts),
            "trigger": _round(bull if side == "bull" else bear),
            "extreme": _round(extreme),
            "move": _round(move),
            "text": (
                f"Nhìn lại: kịch bản {side_vi} kích hoạt trước, ở nến thứ {offset} sau thời điểm "
                f"phân tích (đóng {_vi(close)} USD qua mức {_vi(bull if side == 'bull' else bear)} "
                f"USD); trong 24 nến sau đó giá từng đi tới {_vi(extreme)} USD "
                f"({_vi_signed(move)} USD so với mức kích hoạt)."
            ),
        }
    return {
        "side": None,
        "bar": None,
        "t": None,
        "trigger": None,
        "extreme": None,
        "move": None,
        "text": (
            f"Nhìn lại: trong {LOOKBACK_BARS} nến sau thời điểm phân tích, giá chưa đóng ngoài "
            "mức kích hoạt của cả hai kịch bản."
        ),
    }


# ---------------------------------------------------------------------------
# Phần tổng hợp
# ---------------------------------------------------------------------------


def _levels_text(levels):
    supports = levels["support"]
    resistances = levels["resistance"]
    sup = ", ".join(_vi(s) for s in supports[:3]) if supports else ""
    res = ", ".join(_vi(r) for r in resistances[:3]) if resistances else ""
    if sup and res:
        return f"Hỗ trợ: {sup} USD; kháng cự: {res} USD, là các vùng giá đã phản ứng nhiều lần."
    if res:
        return f"Chưa có hỗ trợ rõ ràng, kháng cự gần nhất ở {res} USD."
    if sup:
        return f"Hỗ trợ gần nhất ở {sup} USD, phía trên chưa có kháng cự rõ ràng."
    return "Chưa xác định được vùng hỗ trợ hay kháng cự rõ ràng."


def _fib_text(fib):
    direction = "tăng" if fib["direction"] == "up" else "giảm"
    lv = fib["levels"]
    return (
        f"Fibonacci sóng {direction} gần nhất ({_vi(fib['low'])}–{_vi(fib['high'])} USD): "
        f"vùng 50–61.8% quanh {_vi(lv['50.0'])}–{_vi(lv['61.8'])} USD — chỉ là vùng tham "
        "chiếu, không phải điểm đảo chiều chắc chắn."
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
        detail = "chưa đọc được yếu tố cơ bản nổi bật nào"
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
            f"Kịch bản tăng kích hoạt khi nến đóng trên {_vi(scenarios['bull']['trigger'])} USD "
            f"(mục tiêu {_vi(scenarios['bull']['target'])}, vô hiệu dưới "
            f"{_vi(scenarios['bull']['invalidation'])}); kịch bản giảm kích hoạt khi giá thủng "
            f"{_vi(scenarios['bear']['trigger'])} USD "
            f"(mục tiêu {_vi(scenarios['bear']['target'])}, vô hiệu trên "
            f"{_vi(scenarios['bear']['invalidation'])})."
        ),
        f"Tổng hợp kỹ thuật và cơ bản, thiên hướng hiện tại là {BIAS_VI[bias]}.",
        RISK_REMINDER,
    ]
    return " ".join(parts)


def _cut_at(rows: list[tuple], timeframe: str, at: int | None) -> int:
    """Số nến được dùng: toàn bộ, hoặc chỉ nến đã đóng tại `at` (không nhìn trước tương lai)."""
    if at is None:
        return len(rows)
    return bisect.bisect_right(rows, at - TF_SECONDS[timeframe], key=lambda row: row[0])


def analyze(timeframe: str, at: int | None = None, fundamentals: dict | None = None) -> dict:
    """Phân tích trên nến thật cắt tại `at`; thiếu dữ liệu thì DataUnavailable."""
    if timeframe not in TF_SECONDS:
        raise ValueError(f"Khung thời gian không hỗ trợ: {timeframe}")
    rows = market_data.real_rows(timeframe)
    if not rows:
        raise market_data.DataUnavailable(f"Chưa có dữ liệu giá XAU/USD cho khung {timeframe}.")
    cut = _cut_at(rows, timeframe, at)
    if cut < MIN_BARS:
        raise market_data.DataUnavailable(
            "Chưa đủ dữ liệu giá thật trước thời điểm phân tích (cần ít nhất "
            f"{MIN_BARS} nến khung {timeframe})."
        )
    candles = [
        {
            "t": int(row[0]),
            "o": float(row[1]),
            "h": float(row[2]),
            "l": float(row[3]),
            "c": float(row[4]),
            "v": float(row[5]),
        }
        for row in rows[max(0, cut - HISTORY_BARS) : cut]
    ]
    as_of_ts = candles[-1]["t"]
    # Lúc nến cuối đóng cửa: mọi khung khác và tin tức cũng chỉ được biết tới đây.
    known_at = as_of_ts + TF_SECONDS[timeframe]
    as_of = market_data.iso_from_ts(known_at)
    day = datetime.fromtimestamp(known_at, tz=timezone.utc).strftime("%Y-%m-%d")
    lower = load_lower_timeframes(timeframe, known_at)
    tf_map = multi_timeframe(timeframe, candles, lower)
    trend = {}
    for key in TREND_KEYS:
        tf_candles = tf_map.get(key)
        trend[key] = "khong_co" if tf_candles is None else classify_trend(tf_candles)
    momentum = analyze_momentum(candles)
    volatility = analyze_volatility(candles)
    levels = find_levels(candles)
    fib = analyze_fibonacci(candles)
    pivots = {key: _round(value) for key, value in indicators.pivots(candles).items()}

    macro_auto = build_macro_auto(day)
    if fundamentals is None:
        fundamentals = fundamentals_from_macro(macro_auto)
    fund_score, supportive, pressure = score_fundamentals(fundamentals)
    bias = combine_bias(trend, fund_score)
    scenarios = build_scenarios(
        timeframe, candles, levels["support"], levels["resistance"], volatility["atr"]
    )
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
    lookback = build_lookback(timeframe, rows, cut, scenarios) if at is not None else None
    return {
        "timeframe": timeframe,
        "as_of": as_of,
        # Nến cho biểu đồ: tối đa 300 nến, kết thúc tại `at` hoặc nến mới nhất.
        "bars": candles[-CHART_BARS:],
        "trend": trend,
        "momentum": momentum,
        "volatility": volatility,
        "levels": levels,
        "fibonacci": fib,
        "pivots": pivots,
        "fundamental_score": fund_score,
        "bias": bias,
        "scenarios": scenarios,
        "macro_auto": macro_auto,
        "recent": build_recent(timeframe, known_at - 1),
        "upcoming": build_upcoming(known_at - 1),
        "lookback": lookback,
        "summary_vi": summary,
        "disclaimer": DISCLAIMER,
    }
