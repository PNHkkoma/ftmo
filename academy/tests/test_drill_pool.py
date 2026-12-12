"""Kiểm thử drill_pool: mỗi mẫu có một chuỗi dương tính và một âm tính dựng tay.

Dữ liệu test dựng trong bộ nhớ, không phụ thuộc MARKET_DATA_DIR.
"""

import pytest

from app.services import drill_pool, indicators

BASE_T = 1_700_000_000
TF = 3600


def bar(t, o, c, h=None, low=None, spread=0.2):
    """Một nến tuple (t, o, h, l, c, v, s); h/l tự suy nếu không chỉ định."""
    if h is None:
        h = max(o, c) + 0.1
    if low is None:
        low = min(o, c) - 0.1
    return (t, o, h, low, c, 100, spread)


def rows_from(closes, t0=BASE_T):
    """Nến từ chuỗi giá đóng: mở bằng đóng trước, biên nhỏ quanh thân."""
    rows = [bar(t0, closes[0], closes[0])]
    for k in range(1, len(closes)):
        rows.append(bar(t0 + k * TF, closes[k - 1], closes[k]))
    return rows


def mirror_rows(rows, k0=2000.0):
    """Lật ngược chuỗi nến qua mức k0: đỉnh thành đáy, mẫu mua thành mẫu bán."""
    out = []
    for t, o, h, low, c, v, s in rows:
        out.append((t, 2 * k0 - o, 2 * k0 - low, 2 * k0 - h, 2 * k0 - c, v, s))
    return out


def find_first(detect, rows, lo=0):
    """(i, ctx, match) của lần kích hoạt đầu tiên; i = None nếu không có."""
    ctx = drill_pool.make_context(rows)
    for i in range(lo, len(rows)):
        match = detect(ctx, i)
        if match is not None:
            return i, ctx, match
    return None, ctx, None


def find_all(detect, rows, lo=0):
    ctx = drill_pool.make_context(rows)
    return [i for i in range(lo, len(rows)) if detect(ctx, i) is not None]


# ---------------------------------------------------------------------------
# Chuỗi dựng tay cho từng mẫu
# ---------------------------------------------------------------------------


def macd_cross_rows():
    """Giảm nhanh dần rồi bật mạnh: hist MACD chuyển dương khi MACD còn âm."""
    closes = [2000.0]
    for k in range(60):
        closes.append(closes[-1] - (0.4 + 0.05 * k))
    for _ in range(6):
        closes.append(closes[-1] + 4.0)
    return rows_from(closes)


def ema_pullback_rows():
    """Trend tăng +2/nến, giá dạt xa EMA20 rồi kéo về chạm và bật lên."""
    closes = [2000.0]
    for _ in range(80):
        closes.append(closes[-1] + 2.0)
    rows = rows_from(closes)

    def ema20_now():
        return indicators.ema([r[4] for r in rows], 20)[-1]

    t_next = rows[-1][0] + TF
    # Nến dạt xa EMA20 rồi nến kéo về sát đường EMA.
    e20 = ema20_now()
    rows.append(bar(t_next, rows[-1][4], rows[-1][4] + 0.5))
    t_next += TF
    e20 = ema20_now()
    pull_close = e20 - 0.44
    rows.append(bar(t_next, rows[-1][4], pull_close, h=rows[-1][4] + 0.1, low=pull_close - 0.2))
    # Nến tín hiệu: chạm EMA20, đóng trên nó và đóng trên giá mở.
    t_next += TF
    e20 = ema20_now()
    sig_close = pull_close + 1.5
    rows.append(bar(t_next, pull_close, sig_close, h=sig_close + 0.1, low=e20 - 0.3))
    return rows


def pinbar_rows():
    """Hai đáy pivot gần nhau quanh 1979.9 rồi pin bar bóng dưới dài chạm vùng đó."""
    rows = []
    t = BASE_T
    price = 2010.0
    for _ in range(30):  # giảm tới hỗ trợ
        rows.append(bar(t, price, price - 1.0, h=price + 0.1, low=price - 1.1))
        price -= 1.0
        t += TF
    support = price - 0.1  # 1979.9
    for _ in range(6):  # bật lên (bóng dưới nằm sát giá đóng)
        rows.append(bar(t, price, price + 0.8, h=price + 0.9, low=price + 0.7))
        price += 0.8
        t += TF
    for _ in range(6):  # rơi lại đúng vùng đáy cũ
        rows.append(bar(t, price, price - 0.8, h=price + 0.1, low=price - 0.9))
        price -= 0.8
        t += TF
    for _ in range(12):  # đi ngang để đáy cũ lọt vào cửa sổ [i-80, i-8]
        rows.append(bar(t, price, price + 0.35, h=price + 0.45, low=price + 0.25))
        price += 0.35
        t += TF
    # Pin bar: thân nhỏ phía trên, bóng dưới chạm hỗ trợ.
    rows.append(bar(t, price, price + 0.1, h=price + 0.2, low=support))
    return rows


def pivot_too_close_rows():
    """Đáy sâu chỉ cách nến pin 3 nến: pivot chưa đủ tuổi để dùng (cần >= 8)."""
    rows = []
    t = BASE_T
    price = 2000.0
    for _ in range(30):  # đi lên đều, không tạo pivot đáy
        rows.append(bar(t, price, price + 0.05))
        price += 0.05
        t += TF
    for _ in range(6):  # giảm sâu tới 1989.x
        rows.append(bar(t, price, price - 2.0, h=price + 0.1, low=price - 2.1))
        price -= 2.0
        t += TF
    for _ in range(2):  # bật nhẹ
        rows.append(bar(t, price, price + 1.0, h=price + 1.1, low=price + 0.9))
        price += 1.0
        t += TF
    # Pin bar giả định: nếu pivot tại đáy (cách 3 nến) được dùng thì mẫu sẽ khớp.
    rows.append(bar(t, price - 1.0, price + 0.1, h=price + 0.2, low=price - 7.6))
    return rows


def _breakout_base_rows():
    """Phần chung: hai đỉnh pivot quanh 2000 rồi đi ngang thấp hơn."""
    rows = []
    t = BASE_T
    price = 1980.0
    for _ in range(19):  # tăng lên 2000
        rows.append(bar(t, price, price + 1.0, h=price + 1.1, low=price - 0.1))
        price += 1.0
        t += TF
    rows.append(bar(t, price, price, h=price + 0.15, low=price - 0.5))  # đỉnh p1 = 2000.1
    t += TF
    for _ in range(4):  # hụt hơi (bóng nến giảm nằm sát giá đóng)
        rows.append(bar(t, price, price - 1.2, h=price - 1.1, low=price - 1.4))
        price -= 1.2
        t += TF
    for _ in range(4):  # lấy lại đỉnh cũ: p2 = 2000.15
        rows.append(bar(t, price, price + 1.2, h=price + 1.3, low=price + 1.1))
        price += 1.2
        t += TF
    rows.append(bar(t, price, price, h=price + 0.15, low=price - 0.5))  # đỉnh p2
    t += TF
    for _ in range(6):  # rời khỏi đỉnh
        rows.append(bar(t, price, price - 1.0, h=price - 0.9, low=price - 1.2))
        price -= 1.0
        t += TF
    for _ in range(7):  # đi ngang bên dưới kháng cự
        rows.append(bar(t, price, price + 0.1, h=price + 0.2, low=price - 0.2))
        price += 0.1
        t += TF
    return rows, t, price


def breakout_rows():
    """Phá lên thật: nến đóng trên kháng cự + 0.2A rồi test lại thành công."""
    rows, t, price = _breakout_base_rows()
    level = rows[28][2]  # đỉnh p2
    rows.append(bar(t, price, price + 8.0, h=price + 8.2, low=price - 0.2))  # nến phá
    t += TF
    rows.append(bar(t, price + 8.0, price + 6.7))  # rút nhẹ, vẫn trên kháng cự
    t += TF
    # Nến tín hiệu: test lại vùng kháng cự, đóng trên mức, đóng trên mở.
    rows.append(bar(t, price + 6.7, price + 7.5, h=price + 7.6, low=level + 0.3))
    return rows


def breakout_fail_rows():
    """Như breakout_rows nhưng nến test lại đóng tụt dưới kháng cự - 0.1A."""
    rows, t, price = _breakout_base_rows()
    rows.append(bar(t, price, price + 8.0, h=price + 8.2, low=price - 0.2))
    t += TF
    rows.append(bar(t, price + 8.0, price + 6.7))
    t += TF
    rows.append(bar(t, price + 6.7, price - 2.0, h=price + 6.8, low=price - 2.2))
    return rows


def false_breakout_rows():
    """Chọc lên kháng cự trong 3 nến gần nhất rồi đóng cửa tụt lại dưới mức."""
    rows, t, price = _breakout_base_rows()
    rows.append(bar(t, price, price + 6.5, h=price + 6.7, low=price - 0.2))  # chọc lên
    t += TF
    rows.append(bar(t, price + 6.5, price + 6.3))  # đứng giá trên mức
    t += TF
    # Nến tín hiệu: đóng sâu dưới kháng cự - 0.1A, đóng dưới mở → bán.
    rows.append(bar(t, price + 6.3, price - 2.0, h=price + 6.4, low=price - 2.2))
    return rows


def false_breakout_fail_rows():
    """Như false_breakout_rows nhưng nến cuối vẫn đóng trên kháng cự - 0.1A."""
    rows, t, price = _breakout_base_rows()
    rows.append(bar(t, price, price + 6.5, h=price + 6.7, low=price - 0.2))
    t += TF
    rows.append(bar(t, price + 6.5, price + 6.3))
    t += TF
    rows.append(bar(t, price + 6.3, price + 6.0, h=price + 6.4, low=price + 5.8))
    return rows


def rsi_divergence_rows():
    """Giảm nhanh tạo đáy RSI sâu, bật rồi giảm chậm tới đáy thấp hơn (RSI cao hơn)."""
    closes = [2000.0]
    for k in range(20):  # đi ngang khởi động chỉ báo
        closes.append(closes[-1] + (0.3 if k % 2 == 0 else -0.3))
    for _ in range(12):  # giảm nhanh
        closes.append(closes[-1] - 1.5)
    for _ in range(6):  # bật
        closes.append(closes[-1] + 0.6)
    for _ in range(12):  # giảm chậm xuống đáy thấp hơn
        closes.append(closes[-1] - 0.55)
    rows = rows_from(closes)
    # Sửa bóng dưới các nến bật lên để không trùng đúng đáy của đợt giảm nhanh
    # (đáy trùng nhau làm mất pivot theo so sánh nghiêm ngặt).
    for k in range(33, 39):
        t, o, h, low, c, v, s = rows[k]
        rows[k] = (t, o, h, c - 0.05, c, v, s)
    # Ba nến bật nhẹ xác nhận pivot đáy tại i-3; nến cuối là nến tín hiệu tăng.
    t_next = rows[-1][0] + TF
    for _ in range(3):
        rows.append(
            bar(t_next, rows[-1][4], rows[-1][4] + 0.3, h=rows[-1][4] + 0.4, low=rows[-1][4] + 0.2)
        )
        t_next += TF
    return rows


def choppy_rows():
    """Dao động ettquement quanh 2000: hệ số hiệu quả Kaufman rất thấp."""
    closes = [2000.0]
    for k in range(120):
        closes.append(closes[-1] + (0.2 if k % 2 == 0 else -0.2))
    return rows_from(closes)


def bollinger_rows(wide_tail=0):
    """Dao động hẹp quanh 2000 rồi nến bung lên đóng trên dải trên.

    wide_tail > 0: thêm các nến dao động rộng ngay trước nến bung để dải
    không còn thuộc nhóm hẹp nhất (dùng cho âm tính).
    """
    closes = [2000.0]
    for k in range(150):
        closes.append(closes[-1] + (0.2 if k % 2 == 0 else -0.2))
    for _ in range(wide_tail):
        closes.append(closes[-1] + (3.0 if len(closes) % 2 else -3.0))
    rows = rows_from(closes)
    t_next = rows[-1][0] + TF
    o = rows[-1][4]
    rows.append(bar(t_next, o, o + 1.8, h=o + 1.9, low=o - 0.1))
    return rows


def trend_rows():
    """Xu hướng tăng đều: không có mẫu nhiễu, không có pin bar/phân kỳ."""
    closes = [2000.0]
    for _ in range(140):
        closes.append(closes[-1] + 1.0)
    return rows_from(closes)


def decline_rows():
    """Xu hướng giảm đều: không pivot, không pullback EMA, không MACD cắt lên."""
    closes = [2000.0]
    for _ in range(140):
        closes.append(closes[-1] - 1.0)
    return rows_from(closes)


# ---------------------------------------------------------------------------
# Dương tính: tìm thấy mẫu và khớp định nghĩa tính lại bằng tay
# ---------------------------------------------------------------------------


def test_macd_cross_positive():
    rows = macd_cross_rows()
    i, ctx, match = find_first(drill_pool.detect_macd_cross, rows, lo=45)
    assert i is not None and match["dir"] == "buy"
    assert all(ctx.hist[j] < 0 for j in range(i - 8, i))
    assert ctx.hist[i] > 0
    assert ctx.macd[i] < 0
    assert rows[i][4] > rows[i][1]


def test_ema_pullback_up_positive():
    rows = ema_pullback_rows()
    i, ctx, match = find_first(drill_pool.detect_ema_pullback_up, rows, lo=70)
    assert i is not None and match["dir"] == "buy"
    a = ctx.atr14[i]
    e20, e50 = ctx.ema20, ctx.ema50
    assert all(e20[j] > e50[j] for j in range(i - 19, i + 1))
    assert e50[i] - e50[i - 20] > 0.5 * a
    assert any(rows[j][4] >= e20[j] + 0.8 * a for j in range(i - 5, i))
    assert rows[i][3] <= e20[i] + 0.1 * a
    assert rows[i][3] > e50[i] - 0.2 * a
    assert rows[i][4] > e20[i] and rows[i][4] > rows[i][1]


def test_pinbar_support_positive():
    rows = pinbar_rows()
    i, ctx, match = find_first(drill_pool.detect_pinbar_support, rows, lo=40)
    assert i is not None and match["dir"] == "buy"
    a = ctx.atr14[i]
    level = match["level"]
    o, h, low, c = rows[i][1], rows[i][2], rows[i][3], rows[i][4]
    body = abs(c - o)
    rng = h - low
    assert rng >= 0.8 * a
    assert min(o, c) - low >= 2.0 * body
    assert min(o, c) - low >= 0.6 * rng
    assert h - max(o, c) <= 0.25 * rng
    assert low <= level + 0.2 * a
    assert c > level
    # Vùng hỗ trợ từ ít nhất 2 pivot đáy cách nhau trong 0.4A.
    lows = [
        p for p, _price in ctx.pivot_lows if i - 80 <= p <= i - 8 and abs(_price - level) <= 0.4 * a
    ]
    assert len(lows) >= 2


def test_pinbar_resistance_positive():
    rows = mirror_rows(pinbar_rows())
    i, ctx, match = find_first(drill_pool.detect_pinbar_resistance, rows, lo=40)
    assert i is not None and match["dir"] == "sell"
    a = ctx.atr14[i]
    o, h, low, c = rows[i][1], rows[i][2], rows[i][3], rows[i][4]
    body = abs(c - o)
    rng = h - low
    assert h - max(o, c) >= 2.0 * body
    assert h - max(o, c) >= 0.6 * rng
    assert min(o, c) - low <= 0.25 * rng
    assert h >= match["level"] - 0.2 * a
    assert c < match["level"]


def test_breakout_retest_positive():
    rows = breakout_rows()
    i, ctx, match = find_first(drill_pool.detect_breakout_retest, rows, lo=25)
    assert i is not None and match["dir"] == "buy"
    a = ctx.atr14[i]
    level = match["level"]
    # Kháng cự từng được test: ít nhất hai đỉnh pivot quanh mức (trong 0.3A).
    peers = [p for p, value in ctx.pivot_highs if abs(value - level) <= 0.3 * a]
    assert len(peers) >= 2
    assert any(rows[j][4] > level + 0.2 * a for j in range(i - 12, i - 1))
    assert rows[i][3] <= level + 0.3 * a
    assert rows[i][4] > level and rows[i][4] > rows[i][1]


def test_breakout_retest_negative():
    """Nến test lại đóng tụt dưới mức thì không còn là mẫu mua."""
    rows = breakout_fail_rows()
    assert find_all(drill_pool.detect_breakout_retest, rows, lo=25) == []


def test_false_breakout_positive_sell():
    rows = false_breakout_rows()
    i, ctx, match = find_first(drill_pool.detect_false_breakout, rows, lo=25)
    assert i is not None and match["dir"] == "sell"
    a = ctx.atr14[i]
    level = match["level"]
    assert any(rows[j][4] > level + 0.1 * a for j in range(i - 3, i))
    assert rows[i][4] < level - 0.1 * a
    assert rows[i][4] < rows[i][1]


def test_false_breakout_positive_buy():
    rows = mirror_rows(false_breakout_rows())
    i, ctx, match = find_first(drill_pool.detect_false_breakout, rows, lo=25)
    assert i is not None and match["dir"] == "buy"
    a = ctx.atr14[i]
    level = match["level"]
    assert any(rows[j][4] < level - 0.1 * a for j in range(i - 3, i))
    assert rows[i][4] > level + 0.1 * a
    assert rows[i][4] > rows[i][1]


def test_false_breakout_negative():
    """Nến cuối vẫn giữ trên mức: không có bẫy, không kích hoạt."""
    rows = false_breakout_fail_rows()
    assert find_all(drill_pool.detect_false_breakout, rows, lo=25) == []


def test_rsi_bull_divergence_positive():
    rows = rsi_divergence_rows()
    i, ctx, match = find_first(drill_pool.detect_rsi_bull_divergence, rows, lo=30)
    assert i is not None and match["dir"] == "buy"
    a = ctx.atr14[i]
    p2 = i - 3
    p2_list = [p for p, _ in ctx.pivot_lows if p == p2]
    assert p2_list
    earlier = [p for p, _ in ctx.pivot_lows if p < p2]
    p1 = earlier[-1]
    assert 8 <= p2 - p1 <= 50
    lows = {p: low for p, low in ctx.pivot_lows}
    assert lows[p2] < lows[p1] - 0.1 * a
    assert ctx.rsi14[p2] > ctx.rsi14[p1] + 4
    assert ctx.rsi14[p1] < 35
    assert rows[i][4] > rows[i][1]


def test_rsi_bear_divergence_positive():
    rows = mirror_rows(rsi_divergence_rows())
    i, ctx, match = find_first(drill_pool.detect_rsi_bear_divergence, rows, lo=30)
    assert i is not None and match["dir"] == "sell"
    a = ctx.atr14[i]
    p2 = i - 3
    highs = {p: high for p, high in ctx.pivot_highs}
    assert p2 in highs
    earlier = [p for p, _ in ctx.pivot_highs if p < p2]
    p1 = earlier[-1]
    assert highs[p2] > highs[p1] + 0.1 * a
    assert ctx.rsi14[p2] < ctx.rsi14[p1] - 4
    assert ctx.rsi14[p1] > 65


def test_ema_pullback_down_positive():
    rows = mirror_rows(ema_pullback_rows())
    i, ctx, match = find_first(drill_pool.detect_ema_pullback_down, rows, lo=70)
    assert i is not None and match["dir"] == "sell"
    a = ctx.atr14[i]
    e20, e50 = ctx.ema20, ctx.ema50
    assert all(e20[j] < e50[j] for j in range(i - 19, i + 1))
    assert rows[i][2] >= e20[i] - 0.1 * a
    assert rows[i][2] < e50[i] + 0.2 * a
    assert rows[i][4] < e20[i] and rows[i][4] < rows[i][1]


def test_choppy_positive():
    rows = choppy_rows()
    i, ctx, match = find_first(drill_pool.detect_choppy, rows, lo=90)
    assert i is not None and match["dir"] == "stand_aside"
    a = ctx.atr14[i]
    j0 = i - 39
    travel = abs(rows[i][4] - rows[j0][4])
    churn = sum(abs(rows[j][4] - rows[j - 1][4]) for j in range(j0 + 1, i + 1))
    assert travel / churn < 0.12
    assert abs(ctx.ema20[i] - ctx.ema50[i]) < 0.3 * a
    assert max(r[2] for r in rows[j0 : i + 1]) - min(r[3] for r in rows[j0 : i + 1]) < 6 * a


# ---------------------------------------------------------------------------
# Âm tính: chuỗi đối lập không kích hoạt
# ---------------------------------------------------------------------------


def test_macd_cross_negative():
    assert find_all(drill_pool.detect_macd_cross, decline_rows(), lo=45) == []


def test_ema_pullback_up_negative():
    assert find_all(drill_pool.detect_ema_pullback_up, decline_rows(), lo=70) == []


def test_pinbar_support_negative():
    assert find_all(drill_pool.detect_pinbar_support, decline_rows(), lo=20) == []


def test_pinbar_resistance_negative():
    assert find_all(drill_pool.detect_pinbar_resistance, trend_rows(), lo=20) == []


def test_rsi_bull_divergence_negative():
    """Xu hướng tăng đều: không có hai đáy pivot với đáy sau thấp hơn."""
    assert find_all(drill_pool.detect_rsi_bull_divergence, trend_rows(), lo=30) == []


def test_choppy_negative():
    assert find_all(drill_pool.detect_choppy, trend_rows(), lo=90) == []


def test_bollinger_squeeze_break_positive():
    rows = bollinger_rows()
    i, ctx, match = find_first(drill_pool.detect_bollinger_squeeze_break, rows, lo=140)
    assert i is not None and match["dir"] == "buy"
    o, h, low, c = rows[i][1], rows[i][2], rows[i][3], rows[i][4]
    assert c > ctx.bb_upper[i]
    assert abs(c - o) >= 0.6 * (h - low)
    # dải tại i-1 thuộc nhóm hẹp nhất của 120 nến trước
    widths = sorted(ctx.bb_upper[j] - ctx.bb_lower[j] for j in range(i - 120, i))
    assert ctx.bb_upper[i - 1] - ctx.bb_lower[i - 1] <= widths[min(int(0.15 * 120), 119)]


def test_bollinger_squeeze_break_negative():
    """Dải vừa rộng lại ngay trước nến bung: không còn là mẫu siết nén."""
    rows = bollinger_rows(wide_tail=30)
    assert find_all(drill_pool.detect_bollinger_squeeze_break, rows, lo=180) == []


def test_pivot_needs_enough_bars_after():
    """Đáy sâu chỉ cách pin bar 3 nến: chưa đủ tuổi, không được dùng."""
    rows = pivot_too_close_rows()
    i, ctx, match = find_first(drill_pool.detect_pinbar_support, rows, lo=35)
    # Nến cuối có đủ hình dáng pin bar và chạm đáy, nhưng pivot đáy tại i-3
    # nằm ngoài cửa sổ [i-80, i-8] nên không được chấp nhận.
    assert match is None


# ---------------------------------------------------------------------------
# Bất biến: không nhìn nến sau i
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "detect,rows_builder,lo",
    [
        (drill_pool.detect_breakout_retest, breakout_rows, 25),
        (drill_pool.detect_false_breakout, false_breakout_rows, 25),
        (drill_pool.detect_pinbar_support, pinbar_rows, 40),
        (drill_pool.detect_rsi_bull_divergence, rsi_divergence_rows, 30),
        (drill_pool.detect_ema_pullback_up, ema_pullback_rows, 70),
        (drill_pool.detect_macd_cross, macd_cross_rows, 45),
        (drill_pool.detect_bollinger_squeeze_break, bollinger_rows, 140),
        (drill_pool.detect_choppy, choppy_rows, 90),
    ],
)
def test_truncating_future_bars_keeps_result(detect, rows_builder, lo):
    rows = rows_builder()
    i, ctx, match = find_first(detect, rows, lo=lo)
    assert i is not None
    truncated = drill_pool.make_context(rows[: i + 1])
    assert detect(truncated, i) == match
