"""Dò mẫu giá trên mảng nến thật đã đóng, không nhìn nến sau vị trí tín hiệu.

Toàn bộ chỉ báo (EMA, RSI, MACD, Bollinger, ATR) và danh sách pivot k=3 được
tính MỘT LẦN cho cả mảng nến trong :class:`DrillContext`. Mỗi mẫu là một hàm
``detect_<loại>(ctx, i) -> dict | None`` đúng định nghĩa trong THIET-KE-V2.md
mục "Luyện tín hiệu"; ``i`` là nến tín hiệu.

Quy ước pivot: một đỉnh/đáy tại vị trí p chỉ được dùng tại i khi p + 3 <= i
(tức pivot đã có đủ 3 nến xác nhận sau nó). Các hàm dò đều thỏa điều kiện này
vì cửa sổ tìm pivot luôn kết thúc ở i - 8 trở về trước.

Định dạng nến đầu vào: tuple ``(t, o, h, l, c, v, s)`` như ``market_data.real_rows``.
"""

from __future__ import annotations

from bisect import bisect_left

from app.services import indicators

# Số nến hai bên để xác nhận một pivot (đỉnh/đáy xoay).
K = 3

# Khoảng cách xa nhất (nến) dùng trong từng mẫu.
RANGE_BREAKOUT = 60  # kháng cự/hỗ trợ cách nến tín hiệu 15..60 nến
RANGE_BREAK_RECENT = 12  # nến phá vỡ nằm trong 12 nến trước tín hiệu
RANGE_PINBAR = 80  # các pivot đáy/đỉnh của vùng hỗ trợ/kháng cự
RANGE_PIVOT_GAP_MIN = 8  # hai pivot của phân kỳ cách nhau ít nhất 8 nến
RANGE_PIVOT_GAP_MAX = 50
RANGE_EMA_TREND = 20
RANGE_EMA_TOUCH = 5
RANGE_MACD_HIST = 8
RANGE_BB_WIDTH = 120
RANGE_CHOP = 40


class DrillContext:
    """Chỉ báo tính sẵn cho một mảng nến; các mảng cùng độ dài ``n``."""

    __slots__ = (
        "n",
        "t",
        "o",
        "h",
        "l",
        "c",
        "ema20",
        "ema50",
        "rsi14",
        "macd",
        "signal",
        "hist",
        "bb_upper",
        "bb_lower",
        "atr14",
        "pivot_highs",
        "pivot_lows",
    )

    def __init__(self, rows: list[tuple]) -> None:
        self.n = len(rows)
        self.t = [r[0] for r in rows]
        self.o = [r[1] for r in rows]
        self.h = [r[2] for r in rows]
        self.l = [r[3] for r in rows]
        self.c = [r[4] for r in rows]
        closes = self.c
        self.ema20 = indicators.ema(closes, 20)
        self.ema50 = indicators.ema(closes, 50)
        self.rsi14 = indicators.rsi(closes, 14)
        macd_line, signal_line, histogram = indicators.macd(closes, 12, 26, 9)
        self.macd = macd_line
        self.signal = signal_line
        self.hist = histogram
        upper, _middle, lower = indicators.bollinger(closes, 20, 2.0)
        self.bb_upper = upper
        self.bb_lower = lower
        # indicators.atr cần nến dạng dict; dựng tạm rồi bỏ đi.
        candles = [{"h": hi, "l": lo, "c": cl} for hi, lo, cl in zip(self.h, self.l, closes)]
        self.atr14 = indicators.atr(candles, 14)
        self.pivot_highs = _find_pivots(self.h, is_high=True)
        self.pivot_lows = _find_pivots(self.l, is_high=False)


def make_context(rows: list[tuple]) -> DrillContext:
    """Tạo DrillContext từ danh sách nến tuple (t, o, h, l, c, v, s)."""
    return DrillContext(rows)


def _find_pivots(values: list[float], is_high: bool) -> list[tuple[int, float]]:
    """Danh sách (vị trí, giá) pivot k=3 tăng dần theo vị trí.

    Pivot đỉnh: giá cao hơn nghiêm ngặt 3 nến trước và 3 nến sau; pivot đáy
    đối lại. So sánh nghiêm ngặt giúp kết quả tất định khi có giá bằng nhau.
    """
    out: list[tuple[int, float]] = []
    n = len(values)
    for p in range(K, n - K):
        value = values[p]
        neighbors = values[p - K : p] + values[p + 1 : p + K + 1]
        if is_high and all(value > x for x in neighbors):
            out.append((p, value))
        elif not is_high and all(value < x for x in neighbors):
            out.append((p, value))
    return out


def _pivots_between(pivots: list[tuple[int, float]], lo: int, hi: int) -> list[tuple[int, float]]:
    """Các pivot có vị trí trong [lo, hi] (danh sách pivot đã tăng dần)."""
    if hi < lo:
        return []
    start = bisect_left(pivots, (lo,))
    out = []
    for entry in pivots[start:]:
        if entry[0] > hi:
            break
        out.append(entry)
    return out


def _atr_at(ctx: DrillContext, i: int) -> float | None:
    """ATR14 tại nến i; None nếu chưa đủ dữ liệu hoặc ATR không dương."""
    value = ctx.atr14[i]
    if value is None or value <= 0:
        return None
    return float(value)


def _has_pivot_before_near(
    pivots: list[tuple[int, float]], i: int, p: int, price: float, tol: float
) -> bool:
    """Có pivot cùng loại trước p (trong 120 nến tính từ i) cách giá không quá tol."""
    for _idx, value in reversed(_pivots_between(pivots, i - 2 * RANGE_BREAKOUT, p - 1)):
        if abs(value - price) <= tol:
            return True
    return False


# ---------------------------------------------------------------------------
# Các hàm dò mẫu. Mỗi hàm trả {"dir", "level"?, "detail": {atr, zone_from, ...}}
# hoặc None. detail["zone_from"] là vị trí nến bắt đầu vùng mẫu (dùng vẽ khung).
# ---------------------------------------------------------------------------


def _break_level(ctx: DrillContext, i: int, a: float, is_high: bool) -> float | None:
    """Mức kháng cự (đỉnh) hoặc hỗ trợ (đáy) cho nhóm mẫu phá vỡ tại nến i.

    Chọn pivot gần i nhất trong [i-60, i-15] mà có thêm một pivot trước đó
    cách giá không quá 0.3A (vùng giá từng được test ít nhất hai lần).
    """
    pivots = ctx.pivot_highs if is_high else ctx.pivot_lows
    for p, price in reversed(_pivots_between(pivots, i - RANGE_BREAKOUT, i - 15)):
        if _has_pivot_before_near(pivots, i, p, price, 0.3 * a):
            return price
    return None


def detect_breakout_retest(ctx: DrillContext, i: int) -> dict | None:
    """Mua: phá kháng cự bằng nến đóng rồi test lại và giữ được mức cũ."""
    a = _atr_at(ctx, i)
    if a is None:
        return None
    o, low, c = ctx.o, ctx.l, ctx.c
    pivots = ctx.pivot_highs
    for p, resistance in reversed(_pivots_between(pivots, i - RANGE_BREAKOUT, i - 15)):
        if not _has_pivot_before_near(pivots, i, p, resistance, 0.3 * a):
            continue
        # Nến phá vỡ: gần nhất trong [i-12, i-2] đóng trên R + 0.2A.
        brk = None
        for b in range(i - 2, i - RANGE_BREAK_RECENT - 1, -1):
            if c[b] > resistance + 0.2 * a:
                brk = b
                break
        if brk is None:
            continue
        # Giữa pivot và nến phá vỡ, mọi nến đóng dưới R + 0.1A.
        if any(c[j] >= resistance + 0.1 * a for j in range(p + 1, brk)):
            continue
        # Sau nến phá vỡ không nến nào đóng dưới R - 0.1A.
        if any(c[j] < resistance - 0.1 * a for j in range(brk + 1, i + 1)):
            continue
        # Nến tín hiệu test lại mức và giữ trên nó.
        if low[i] <= resistance + 0.3 * a and c[i] > resistance and c[i] > o[i]:
            return {
                "dir": "buy",
                "level": resistance,
                "detail": {"atr": a, "zone_from": p},
            }
    return None


def detect_false_breakout(ctx: DrillContext, i: int) -> dict | None:
    """Bẫy phá vỡ: nến chọc qua mức cũ rồi đóng cửa quay trở lại.

    Ở kháng cự → bán; đối xứng ở hỗ trợ → mua. Ưu tiên kiểm tra phía kháng cự.
    """
    a = _atr_at(ctx, i)
    if a is None:
        return None
    hit = _false_break_one_side(ctx, i, a, is_high=True)
    if hit is not None:
        return hit
    return _false_break_one_side(ctx, i, a, is_high=False)


def _false_break_one_side(ctx: DrillContext, i: int, a: float, is_high: bool) -> dict | None:
    o, c = ctx.o, ctx.c
    pivots = ctx.pivot_highs if is_high else ctx.pivot_lows
    tol = 0.1 * a
    for p, level in reversed(_pivots_between(pivots, i - RANGE_BREAKOUT, i - 15)):
        if not _has_pivot_before_near(pivots, i, p, level, 0.3 * a):
            continue
        # Một nến trong [i-3, i-1] chọc qua mức (đóng ngoài mức cũ).
        broke = any(c[j] > level + tol if is_high else c[j] < level - tol for j in range(i - 3, i))
        if not broke:
            continue
        if is_high and c[i] < level - tol and c[i] < o[i]:
            return {"dir": "sell", "level": level, "detail": {"atr": a, "zone_from": p}}
        if not is_high and c[i] > level + tol and c[i] > o[i]:
            return {"dir": "buy", "level": level, "detail": {"atr": a, "zone_from": p}}
    return None


def detect_pinbar_support(ctx: DrillContext, i: int) -> dict | None:
    """Mua: pin bar bóng dưới dài chạm vùng hỗ trợ tạo bởi các pivot đáy gần nhau."""
    return _pinbar_one_side(ctx, i, is_high=False)


def detect_pinbar_resistance(ctx: DrillContext, i: int) -> dict | None:
    """Bán: pin bar bóng trên dài chạm vùng kháng cự tạo bởi các pivot đỉnh gần nhau."""
    return _pinbar_one_side(ctx, i, is_high=True)


def _pinbar_one_side(ctx: DrillContext, i: int, is_high: bool) -> dict | None:
    a = _atr_at(ctx, i)
    if a is None:
        return None
    pivots = ctx.pivot_highs if is_high else ctx.pivot_lows
    window = _pivots_between(pivots, i - RANGE_PINBAR, i - 8)
    level = None
    zone_from = None
    # Nhóm quanh pivot gần i nhất: cần thêm ít nhất một pivot cùng loại cách
    # giá không quá 0.4A; mức S là trung bình cả nhóm.
    for anchor_idx, anchor_price in reversed(window):
        cluster = [
            (idx, price)
            for idx, price in window
            if idx <= anchor_idx and abs(price - anchor_price) <= 0.4 * a
        ]
        if len(cluster) >= 2:
            level = sum(price for _idx, price in cluster) / len(cluster)
            zone_from = cluster[0][0]
            break
    if level is None:
        return None
    o, h, low, c = ctx.o[i], ctx.h[i], ctx.l[i], ctx.c[i]
    body = abs(c - o)
    rng = h - low
    if rng <= 0 or rng < 0.8 * a:
        return None
    if is_high:
        far_wick = h - max(o, c)  # bóng trên
        near_wick = min(o, c) - low  # bóng dưới (đối xứng của mẫu mua)
    else:
        far_wick = min(o, c) - low  # bóng dưới
        near_wick = h - max(o, c)
    if far_wick < 2.0 * body or far_wick < 0.6 * rng or near_wick > 0.25 * rng:
        return None
    if is_high:
        if h < level - 0.2 * a or c >= level:
            return None
        return {"dir": "sell", "level": level, "detail": {"atr": a, "zone_from": zone_from}}
    if low > level + 0.2 * a or c <= level:
        return None
    return {"dir": "buy", "level": level, "detail": {"atr": a, "zone_from": zone_from}}


def detect_rsi_bull_divergence(ctx: DrillContext, i: int) -> dict | None:
    """Mua: hai đáy pivot gần nhất, đáy sau thấp hơn nhưng RSI cao hơn (RSI1 < 35)."""
    return _rsi_divergence(ctx, i, is_high=False)


def detect_rsi_bear_divergence(ctx: DrillContext, i: int) -> dict | None:
    """Bán: hai đỉnh pivot gần nhất, đỉnh sau cao hơn nhưng RSI thấp hơn (RSI1 > 65)."""
    return _rsi_divergence(ctx, i, is_high=True)


def _rsi_divergence(ctx: DrillContext, i: int, is_high: bool) -> dict | None:
    a = _atr_at(ctx, i)
    if a is None:
        return None
    pivots = ctx.pivot_highs if is_high else ctx.pivot_lows
    prices = ctx.h if is_high else ctx.l
    p2 = i - 3
    if not _pivots_between(pivots, p2, p2):
        return None
    earlier = _pivots_between(pivots, 0, p2 - 1)
    if not earlier:
        return None
    p1 = earlier[-1][0]
    gap = p2 - p1
    if gap < RANGE_PIVOT_GAP_MIN or gap > RANGE_PIVOT_GAP_MAX:
        return None
    price1, price2 = prices[p1], prices[p2]
    rsi1, rsi2 = ctx.rsi14[p1], ctx.rsi14[p2]
    if rsi1 is None or rsi2 is None:
        return None
    if is_high:
        # Đỉnh sau cao hơn nhưng RSI thấp hơn; RSI cũ phải ở vùng quá mua.
        if not (price2 > price1 + 0.1 * a and rsi2 < rsi1 - 4 and rsi1 > 65):
            return None
    else:
        # Đáy sau thấp hơn nhưng RSI cao hơn; RSI cũ phải ở vùng quá bán.
        if not (price2 < price1 - 0.1 * a and rsi2 > rsi1 + 4 and rsi1 < 35):
            return None
    # Nến tín hiệu xác nhận theo hướng mẫu: phân kỳ tăng cần nến xanh,
    # phân kỳ giảm cần nến đỏ.
    if is_high:
        if ctx.c[i] >= ctx.o[i]:
            return None
    elif ctx.c[i] <= ctx.o[i]:
        return None
    return {
        "dir": "sell" if is_high else "buy",
        "level": price2,
        "detail": {
            "atr": a,
            "zone_from": p1,
            "gap": gap,
            "rsi1": round(rsi1, 1),
            "rsi2": round(rsi2, 1),
        },
    }


def detect_ema_pullback_up(ctx: DrillContext, i: int) -> dict | None:
    """Mua: xu hướng tăng lành mạnh, giá kéo về EMA20 rồi đóng cửa bật lên."""
    return _ema_pullback(ctx, i, is_up=True)


def detect_ema_pullback_down(ctx: DrillContext, i: int) -> dict | None:
    """Bán: xu hướng giảm lành mạnh, giá hồi lên EMA20 rồi đóng cửa quay xuống."""
    return _ema_pullback(ctx, i, is_up=False)


def _ema_pullback(ctx: DrillContext, i: int, is_up: bool) -> dict | None:
    a = _atr_at(ctx, i)
    if a is None:
        return None
    e20, e50, o, h, low, c = ctx.ema20, ctx.ema50, ctx.o, ctx.h, ctx.l, ctx.c
    # EMA20 và EMA50 đã tách đúng chiều suốt 20 nến.
    for j in range(i - RANGE_EMA_TREND + 1, i + 1):
        v20, v50 = e20[j], e50[j]
        if v20 is None or v50 is None:
            return None
        if is_up and v20 <= v50:
            return None
        if not is_up and v20 >= v50:
            return None
    base = e50[i - RANGE_EMA_TREND]
    if base is None:
        return None
    slope = e50[i] - base
    if is_up and slope <= 0.5 * a:
        return None
    if not is_up and slope >= -0.5 * a:
        return None
    # Gần đây giá từng dạt xa EMA20 (đà xu hướng) trong 5 nến trước.
    stretched = False
    for j in range(i - RANGE_EMA_TOUCH, i):
        v20 = e20[j]
        if v20 is None:
            return None
        if is_up and c[j] >= v20 + 0.8 * a:
            stretched = True
        if not is_up and c[j] <= v20 - 0.8 * a:
            stretched = True
    if not stretched:
        return None
    # Nến tín hiệu: chạm EMA20 nhưng không thủng sâu xuống EMA50, đóng đúng chiều.
    v20, v50 = e20[i], e50[i]
    if v20 is None or v50 is None:
        return None
    if is_up:
        if not (low[i] <= v20 + 0.1 * a and low[i] > v50 - 0.2 * a):
            return None
        if not (c[i] > v20 and c[i] > o[i]):
            return None
    else:
        if not (h[i] >= v20 - 0.1 * a and h[i] < v50 + 0.2 * a):
            return None
        if not (c[i] < v20 and c[i] < o[i]):
            return None
    return {
        "dir": "buy" if is_up else "sell",
        "level": v20,
        "detail": {"atr": a, "zone_from": i - RANGE_EMA_TREND},
    }


def detect_macd_cross(ctx: DrillContext, i: int) -> dict | None:
    """Mua: histogram MACD chuyển dương sau 8 nến âm, đường MACD còn dưới 0."""
    a = _atr_at(ctx, i)
    if a is None:
        return None
    hist = ctx.hist
    for j in range(i - RANGE_MACD_HIST, i):
        value = hist[j]
        if value is None or value >= 0:
            return None
    if hist[i] is None or hist[i] <= 0:
        return None
    macd_now = ctx.macd[i]
    if macd_now is None or macd_now >= 0:
        return None
    if ctx.c[i] <= ctx.o[i]:
        return None
    return {"dir": "buy", "detail": {"atr": a, "zone_from": i - RANGE_MACD_HIST}}


def detect_bollinger_squeeze_break(ctx: DrillContext, i: int) -> dict | None:
    """Mua: dải Bollinger siết hẹp rồi nến đóng trên dải trên với thân lớn."""
    a = _atr_at(ctx, i)
    if a is None:
        return None
    o, h, low, c = ctx.o[i], ctx.h[i], ctx.l[i], ctx.c[i]
    rng = h - low
    if rng <= 0 or abs(c - o) < 0.6 * rng:
        return None
    upper = ctx.bb_upper[i]
    if upper is None or c <= upper:
        return None
    widths = []
    for j in range(i - RANGE_BB_WIDTH, i):
        hi = ctx.bb_upper[j]
        lo = ctx.bb_lower[j]
        if hi is None or lo is None:
            return None
        widths.append(hi - lo)
    current = widths[-1]  # độ rộng dải tại i - 1 (đọc trước khi sắp xếp)
    widths.sort()
    # Ngưỡng "phân vị 15": phần tử thứ int(0.15 * số nến) của dải đã sắp.
    p15 = widths[min(int(0.15 * len(widths)), len(widths) - 1)]
    if current > p15:
        return None
    return {"dir": "buy", "level": upper, "detail": {"atr": a, "zone_from": i - 20}}


def detect_choppy(ctx: DrillContext, i: int) -> dict | None:
    """Đứng ngoài: thị trường nhiễu theo hệ số hiệu quả Kaufman trên 40 nến."""
    a = _atr_at(ctx, i)
    if a is None:
        return None
    e20, e50 = ctx.ema20[i], ctx.ema50[i]
    if e20 is None or e50 is None or abs(e20 - e50) >= 0.3 * a:
        return None
    j0 = i - RANGE_CHOP + 1
    closes = ctx.c
    travel = abs(closes[i] - closes[j0])
    churn = sum(abs(closes[j] - closes[j - 1]) for j in range(j0 + 1, i + 1))
    if churn <= 0 or travel / churn >= 0.12:
        return None
    if max(ctx.h[j0 : i + 1]) - min(ctx.l[j0 : i + 1]) >= 6 * a:
        return None
    return {"dir": "stand_aside", "detail": {"atr": a, "zone_from": j0}}


# Thứ tự dò cố định; choppy luôn xét sau vì chỉ nhận khi không mẫu nào khác
# xuất hiện tại cùng nến ("không trùng mẫu khác" trong THIET-KE-V2.md).
DIRECTIONAL_PATTERNS: tuple[tuple[str, object], ...] = (
    ("breakout_retest", detect_breakout_retest),
    ("false_breakout", detect_false_breakout),
    ("pinbar_support", detect_pinbar_support),
    ("pinbar_resistance", detect_pinbar_resistance),
    ("rsi_bull_divergence", detect_rsi_bull_divergence),
    ("rsi_bear_divergence", detect_rsi_bear_divergence),
    ("ema_pullback_up", detect_ema_pullback_up),
    ("ema_pullback_down", detect_ema_pullback_down),
    ("macd_cross", detect_macd_cross),
    ("bollinger_squeeze_break", detect_bollinger_squeeze_break),
)

PATTERN_IDS: tuple[str, ...] = tuple(type_id for type_id, _ in DIRECTIONAL_PATTERNS) + (
    "choppy_no_trade",
)
