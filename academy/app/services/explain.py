"""Giải thích một lệnh đã đóng theo đúng thuật toán và thứ tự trong THIET-KE-V2.md.

Đọc nến thật từ kho dữ liệu, ghép với lịch kinh tế và sự kiện lớn đã kiểm nguồn,
rồi gom các yếu tố đúng (theo thứ tự 1–11) và chốt kết luận cho người mới.
Quan hệ tin–giá luôn dùng "trùng thời điểm", không khẳng định nhân quả.
"""

import statistics
import threading
from bisect import bisect_left

from app.services import context, indicators, market_data
from app.services.market_data import PRACTICE_START, DataUnavailable

TF_SECONDS = market_data.TF_SECONDS
HIGHER_TF = {"M15": "H4", "H1": "H4", "H4": "D1", "D1": "D1"}
# Tin cách giờ mở nến tối đa 15 phút vẫn tính là trùng nến (hợp đồng: 900 giây).
NEWS_WINDOW_BEFORE = 900
# "Vào lệnh sát tin" chỉ khi tin ra trong vòng 24 giờ kể từ lúc nến vào lệnh đóng.
KNOWN_EVENT_MAX_WAIT = 86400
ATR_PERIOD = 14
MEDIAN_BARS = 100
AFTER_BARS = 40
BASE_RATE_MAX_SAMPLES = 400
# Mỗi mẫu base_rate nhìn tới tối đa 200 nến phía sau.
BASE_RATE_HORIZON = 200
BASE_RATE_CACHE_MAX = 32
# Chỉ gọi là gap khi giá mở nến ra lệch ít nhất 0.3·ATR so với giá đóng nến trước.
GAP_MIN_ATR = 0.3

# Đơn trợ cấp thất nghiệp tuần không tính là "tin lớn biết trước".
_JOBLESS_CODES = {"initial-jobless-claims"}

# Câu chốt verdict cho tin/sự kiện KHÔNG có trong lịch kinh tế (từ events.json).
UNEXPECTED_NEWS_NEXT = (
    "Tin như vậy không có trong lịch, thứ bảo vệ bạn là cắt lỗ và khối lượng nhỏ."
)

GROUP_MARKET = "market"
GROUP_AVOIDABLE = "avoidable"
GROUP_NORMAL = "normal"
GROUP_INFO = "info"

# Ánh xạ yếu tố -> id bài học trên trang (js/lessons).
FACTOR_LESSONS = {
    "weekend_gap": ["ch2-l6", "ch2-l7"],
    "gap": ["ch2-l7"],
    "news_shock": ["ch4-l10"],
    "known_event": ["ch4-l10"],
    "news_drift": ["ch4-l10", "ch5-l1"],
    "unexplained_shock": ["ch3-l8"],
    "no_sl": ["ch2-l5", "ch5-l1"],
    "counter_trend": ["ch3-l2", "ch3-l4", "ch3-l10"],
    "tight_sl": ["ch3-l8", "ch5-l2"],
    "chase": ["ch3-l4", "ch5-l6"],
    "poor_rr": ["ch5-l3"],
    "swept_then_right": ["ch3-l3", "ch5-l7"],
    "normal_noise": ["ch5-l4"],
}

VERDICT_LABELS = {
    "avoidable": "Có thể tránh",
    "market": "Chủ yếu do thị trường",
    "normal": "Thua bình thường",
    "good_win": "Thắng đúng bài",
    "lucky_win": "Thắng nhưng có lỗi",
    "flat": "Hòa vốn",
}

_factor_titles = {
    "weekend_gap": "Vướng gap cuối tuần",
    "gap": "Gap khi mở phiên",
    "news_shock": "Nến sốc trùng tin",
    "known_event": "Vào lệnh trước tin lớn",
    "news_drift": "Giá đi ngược khi thị trường phản ứng với tin lớn",
    "unexplained_shock": "Nến sốc không rõ tin",
    "no_sl": "Không có cắt lỗ",
    "counter_trend": "Đi ngược xu hướng",
    "tight_sl": "Cắt lỗ quá chặt",
    "chase": "Đuổi giá",
    "poor_rr": "Lãi mục tiêu quá mỏng",
    "swept_then_right": "Bị quét cắt lỗ rồi giá đi đúng",
    "normal_noise": "Nhịp thua bình thường",
}

# Tiêu đề verdict theo yếu tố quyết định, không trùng label.
_VERDICT_TITLES = {
    "weekend_gap": "Giữ lệnh qua cuối tuần và gặp gap",
    "known_event": "Vào lệnh ngay trước tin đã có lịch",
    "no_sl": "Không đặt cắt lỗ",
    "news_shock": "Giá giật mạnh đúng lúc có tin",
    "gap": "Giá nhảy qua mức cắt lỗ",
    "news_drift": "Giá đi ngược khi thị trường phản ứng với tin lớn",
    "unexplained_shock": "Nến giật bất thường, không rõ nguyên nhân",
    "counter_trend": "Đi ngược xu hướng",
    "tight_sl": "Cắt lỗ nằm trong vùng nhiễu",
    "chase": "Vào lệnh khi giá đã chạy xa",
    "normal_noise": "Nhịp biến động bình thường",
    "normal": "Nhịp biến động bình thường",
    "good_win": "Vào đúng bài và được trả công",
    "lucky_win": "Có lãi, nhưng cách vào còn lỗi",
    "flat": "Gần như hòa vốn",
}

# Một việc nên làm lần sau, theo yếu tố quyết định của verdict.
_NEXT_STEP = {
    "weekend_gap": "Lần sau, cân nhắc đóng lệnh trước cuối tuần để không vấp gap mở phiên.",
    "known_event": (
        "Lần sau, kiểm tra lịch kinh tế trước khi vào lệnh thay vì đặt cược ngay trước tin lớn."
    ),
    "no_sl": "Lần sau, đặt cắt lỗ ngay khi vào lệnh để mức lỗ luôn biết trước.",
    "news_shock": "Lần sau, xem trước lịch tin để lường trước những nến có thể biến động mạnh.",
    "gap": "Lần sau, tính cả rủi ro giá mở lệch (gap) khi giữ lệnh qua đêm.",
    "unexplained_shock": (
        "Lần sau, giữ cỡ lệnh nhỏ vì thị trường luôn có thể biến động ngoài mọi dự đoán."
    ),
    "counter_trend": (
        "Lần sau, kiểm tra hướng EMA20 so với EMA50 ở cả hai khung trước khi vào lệnh."
    ),
    "tight_sl": "Lần sau, đặt cắt lỗ ngoài vùng nhiễu, ví dụ từ 1 lần ATR trở lên.",
    "chase": "Lần sau, chờ giá hồi về gần EMA20 rồi mới vào lệnh.",
    "normal_noise": (
        "Lần sau, giữ cỡ lệnh ổn định để những nhịp thua bình thường không ảnh hưởng lớn."
    ),
    "good_win": "Giữ cách vào lệnh như vậy cho những lần sau.",
    "flat": "Lần sau, cho kịch bản thêm thời gian diễn ra hoặc chọn thời điểm vào rõ ràng hơn.",
}

# Thứ tự yếu tố quyết định cho lệnh lỗ, đúng thứ tự ưu tiên của bảng verdict.
_DECIDING_GROUPS = (
    ("weekend_gap", "known_event", "no_sl"),
    ("news_shock", "gap", "unexplained_shock", "news_drift"),
    ("counter_trend", "tight_sl", "chase"),
    ("normal_noise",),
)

_atr_cache: dict[tuple, list[float | None]] = {}
_atr_lock = threading.Lock()
_base_rate_cache: dict[tuple, dict] = {}
_base_rate_lock = threading.Lock()


def _fmt(value: float, digits: int = 2) -> str:
    return context.format_number(round(value, digits), digits)


def _fmt_hours(seconds: float) -> str:
    if seconds < 3600:
        return f"{max(1, round(seconds / 60))} phút"
    hours = seconds / 3600
    if abs(hours - round(hours)) < 0.05:
        return f"{round(hours)} giờ"
    return f"{_fmt(hours, 1)} giờ"


def _atr_series(rows: list[tuple]) -> list[float | None]:
    """ATR14 làm việc trực tiếp với tuple nến, cùng thuật toán với indicators.atr."""
    n = len(rows)
    out: list[float | None] = [None] * n
    if n <= ATR_PERIOD:
        return out
    true_ranges: list[float] = []
    prev_close: float | None = None
    for row in rows:
        high, low, close = row[2], row[3], row[4]
        if prev_close is None:
            true_ranges.append(high - low)
        else:
            true_ranges.append(max(high - low, abs(high - prev_close), abs(low - prev_close)))
        prev_close = close
    current = sum(true_ranges[:ATR_PERIOD]) / ATR_PERIOD
    out[ATR_PERIOD - 1] = current
    for i in range(ATR_PERIOD, n):
        current = (current * (ATR_PERIOD - 1) + true_ranges[i]) / ATR_PERIOD
        out[i] = current
    return out


def _cached_atr(timeframe: str, rows: list[tuple]) -> list[float | None]:
    key = (str(market_data.csv_path(timeframe)), market_data.data_mtime(timeframe))
    with _atr_lock:
        cached = _atr_cache.get(key)
    if cached is not None:
        return cached
    series = _atr_series(rows)
    with _atr_lock:
        if len(_atr_cache) >= 8:
            _atr_cache.clear()
        _atr_cache[key] = series
    return series


def _bar_index_of(rows: list[tuple], timeframe: str, t: int) -> int | None:
    """Chỉ số nến có giờ mở nến đúng bằng t; None nếu không có trong dữ liệu."""
    index = market_data.index_at(timeframe, t)
    if index is None or rows[index][0] != t:
        return None
    return index


def _ema_pair(rows: list[tuple], upto_index: int) -> tuple[float | None, float | None]:
    """EMA20 và EMA50 tính trên giá đóng tới và gồm nến tại upto_index."""
    closes = [row[4] for row in rows[: upto_index + 1]]
    e20 = indicators.ema(closes, 20)
    e50 = indicators.ema(closes, 50)
    return (e20[-1] if e20 else None), (e50[-1] if e50 else None)


def _events_covering(key_t: int, tf_sec: int) -> list[dict]:
    """Mục events.json giao với nến then chốt [key_t, key_t + tf_sec)."""
    out = []
    for item in context.news_items():
        start = context.iso_to_epoch(item.get("from", ""))
        end = context.iso_to_epoch(item.get("to", ""))
        if start is None or end is None:
            continue
        if start <= key_t + tf_sec - 1 and end >= key_t:
            out.append(item)
    return out


def _event_label(event: dict) -> str:
    """Tên sự kiện trong câu giải thích: câu flash cho events.json, tiêu đề Việt cho lịch.

    title/body của events.json có thể kể cả diễn biến giá về sau nên không bao giờ
    được đưa vào câu; mục events.json luôn nhắc bằng câu flash trong dấu «».
    """
    if not event.get("code"):
        flash = str(event.get("flash") or "").strip()
        if flash:
            return flash
    return context.event_title(event)


def _closed_before_reveal(key_t: int, tf_sec: int, event: dict) -> bool:
    """Nến then chốt đóng trước khi sự kiện events.json ra công chúng chưa.

    Nến [key_t, key_t + tf_sec) đóng tại key_t + tf_sec; đóng trước hoặc đúng
    lúc `reveal` nghĩa là cả biến động trong nến diễn ra khi tin chưa công bố.
    """
    reveal = context.iso_to_epoch(str(event.get("reveal") or ""))
    return reveal is not None and key_t + tf_sec <= reveal


def _not_yet_public(item: dict, now: int | None) -> bool:
    """Mục events.json CHƯA ra công chúng tại mốc `now` của phiên phát lại chưa.

    reveal > now nghĩa là lúc nến hiện tại tin vẫn chưa công bố: không được nêu
    flash/title của nó ở bất kỳ đâu trong phản hồi.
    """
    if now is None:
        return False
    reveal = context.iso_to_epoch(str(item.get("reveal") or ""))
    return reveal is not None and reveal > now


def _actual_not_public(event: dict, now: int | None) -> bool:
    """Sự kiện lịch có giờ phát hành sau mốc `now`: số thực tế chưa được công bố."""
    return now is not None and int(event.get("t", 0)) > now


def _public_events_items(items: list[dict], now: int | None) -> list[dict]:
    """Các mục events.json đã công cộng tại mốc `now` (không lọc khi phiên đã kết thúc)."""
    return [item for item in items if not _not_yet_public(item, now)]


def _known_big_news(entry_time: int, exit_time: int, key_t: int, tf_sec: int) -> list[dict]:
    """Tin impact 3 của Mỹ (trừ trợ cấp tuần) từ giờ đóng nến vào lệnh trở đi,
    trùng nến then chốt: từ 15 phút trước giờ mở nến tới hết nến
    (tin nằm giữa nến — ví dụ NFP 13:30 trong nến H1 mở 13:00 — cũng được tính).
    Chỉ tính tin ra trong 24 giờ sau khi vào lệnh: lệnh giữ nhiều ngày gặp tin là
    chuyện tất nhiên, không phải lỗi vào lệnh sát tin."""
    out = []
    for event in context.calendar_between(entry_time, exit_time + tf_sec - 1):
        if event.get("country") != "US" or event.get("impact") != 3:
            continue
        if str(event.get("code") or "") in _JOBLESS_CODES:
            continue
        if not (key_t - NEWS_WINDOW_BEFORE <= event["t"] < key_t + tf_sec):
            continue
        # Chỉ tính tin từ giờ đóng nến vào lệnh trở đi (chịu sai số 900 giây).
        wait = event["t"] - (entry_time + tf_sec)
        if not -NEWS_WINDOW_BEFORE <= wait <= KNOWN_EVENT_MAX_WAIT:
            continue
        out.append(event)
    return out


def _find_key_bar(
    rows: list[tuple], entry_index: int, exit_index: int, direction: int, winning: bool
) -> tuple[int, float]:
    """Nến có mức đi ngược lớn nhất so với giá đóng nến trước (lệnh lãi: mức thuận lớn nhất)."""
    if exit_index <= entry_index:
        return entry_index, 0.0
    best_index = entry_index + 1
    best_move = None
    for i in range(entry_index + 1, exit_index + 1):
        prev_close = rows[i - 1][4]
        bar = rows[i]
        if winning:
            move = (bar[2] - prev_close) if direction > 0 else (prev_close - bar[3])
        else:
            move = (prev_close - bar[3]) if direction > 0 else (bar[2] - prev_close)
        if best_move is None or move > best_move:
            best_move = move
            best_index = i
    return best_index, float(best_move)


def _shock(rows: list[tuple], key_index: int) -> float | None:
    """Biên nến then chốt chia trung vị biên của tối đa 100 nến đứng trước nó."""
    if key_index <= 0:
        return None
    before = rows[max(0, key_index - MEDIAN_BARS) : key_index]
    ranges = [row[2] - row[3] for row in before]
    if not ranges:
        return None
    median = statistics.median(ranges)
    if median <= 0:
        return None
    return (rows[key_index][2] - rows[key_index][3]) / median


def _target_hit(
    rows: list[tuple], exit_index: int, direction: int, target: float
) -> tuple[bool, int | None]:
    """Giá có đạt mức target trong AFTER_BARS nến sau khi đóng lệnh (không xét nến ra)."""
    for offset, row in enumerate(rows[exit_index + 1 : exit_index + 1 + AFTER_BARS], start=1):
        high, low = row[2], row[3]
        if (direction > 0 and high >= target) or (direction < 0 and low <= target):
            return True, offset
    return False, None


def _after_stats(
    rows: list[tuple],
    exit_index: int,
    direction: int,
    exit_price: float,
    risk: float,
    target: float,
) -> dict:
    hit, bars = _target_hit(rows, exit_index, direction, target)
    best_r = 0.0
    worst_r = 0.0
    for row in rows[exit_index + 1 : exit_index + 1 + AFTER_BARS]:
        favorable = (row[2] if direction > 0 else row[3]) - exit_price
        adverse = (row[3] if direction > 0 else row[2]) - exit_price
        best_r = max(best_r, direction * favorable / risk)
        worst_r = min(worst_r, direction * adverse / risk)
    return {
        "hit_tp": hit,
        "bars_to_tp": bars,
        "best_r": round(best_r, 2),
        "worst_r": round(worst_r, 2),
    }


def _compute_base_rate(
    rows: list[tuple], atr_series: list[float | None], direction: int, sl_a: float, tp_a: float
) -> dict:
    """Tỷ lệ SL/TP trước trên các nến vào cách đều từ PRACTICE_START, cùng chiều.

    Mỗi mẫu nhìn tới tối đa BASE_RATE_HORIZON nến phía sau; cùng nến chạm cả hai thì tính SL.
    """
    lo = bisect_left(rows, PRACTICE_START, key=lambda row: row[0])
    hi = len(rows) - 1
    span = hi - lo
    if span <= 0:
        return {"n": 0, "sl_first_pct": 0.0, "tp_first_pct": 0.0}
    step = max(1, span // BASE_RATE_MAX_SAMPLES)
    indices = list(range(lo, hi + 1, step))[:BASE_RATE_MAX_SAMPLES]
    sl_first = 0
    tp_first = 0
    evaluated = 0
    for idx in indices:
        atr = atr_series[idx]
        if atr is None or atr <= 0:
            continue
        entry = rows[idx][4]
        sl_price = entry - direction * sl_a * atr
        tp_price = entry + direction * tp_a * atr
        evaluated += 1
        for row in rows[idx + 1 : idx + 1 + BASE_RATE_HORIZON]:
            high, low = row[2], row[3]
            sl_hit = low <= sl_price if direction > 0 else high >= sl_price
            tp_hit = high >= tp_price if direction > 0 else low <= tp_price
            if sl_hit:  # cùng nến chạm cả hai thì tính SL trước
                sl_first += 1
                break
            if tp_hit:
                tp_first += 1
                break
    n = evaluated
    return {
        "n": n,
        "sl_first_pct": round(100.0 * sl_first / n, 1) if n else 0.0,
        "tp_first_pct": round(100.0 * tp_first / n, 1) if n else 0.0,
    }


def base_rate(timeframe: str, direction: int, sl_a: float, tp_a: float) -> dict:
    """Kết quả phép thử với cache theo khung, chiều và khoảng SL/TP làm tròn 0.1 ATR."""
    sl_a = round(sl_a, 1)
    tp_a = round(tp_a, 1)
    rows = market_data.real_rows(timeframe)
    if not rows:
        return {"n": 0, "sl_first_pct": 0.0, "tp_first_pct": 0.0}
    key = (
        str(market_data.csv_path(timeframe)),
        market_data.data_mtime(timeframe),
        timeframe,
        direction,
        sl_a,
        tp_a,
    )
    with _base_rate_lock:
        cached = _base_rate_cache.get(key)
    if cached is not None:
        return cached
    result = _compute_base_rate(rows, _cached_atr(timeframe, rows), direction, sl_a, tp_a)
    with _base_rate_lock:
        if len(_base_rate_cache) >= BASE_RATE_CACHE_MAX:
            _base_rate_cache.clear()
        _base_rate_cache[key] = result
    return result


def _counter_trend(timeframe: str, entry_time: int, atr: float, direction: int) -> tuple[bool, str]:
    """EMA20 ngược hướng lệnh (và lệch đủ 0.3A) ở cả khung hiện tại lẫn khung lớn hơn."""
    threshold = 0.3 * atr
    checked = []
    decided_at = entry_time + TF_SECONDS[timeframe]
    for tf in dict.fromkeys((timeframe, HIGHER_TF[timeframe])):
        # Chỉ dùng nến đã đóng lúc quyết định; nến khung lớn đang chạy chứa giá tương lai.
        index = market_data.index_at(tf, decided_at - TF_SECONDS[tf])
        rows = market_data.real_rows(tf)
        if index is None or rows is None:
            return False, ""
        e20, e50 = _ema_pair(rows, index)
        if e20 is None or e50 is None:
            return False, ""
        if (e20 - e50) * direction >= 0 or abs(e20 - e50) < threshold:
            return False, ""
        checked.append(tf)
    return True, ", ".join(checked)


def _deciding_factor(code: str, pnl: float, risk: float, factors: list[dict]) -> dict | None:
    """Yếu tố quyết định verdict, theo đúng thứ tự ưu tiên của bảng verdict."""
    if code == "flat":
        return None
    if pnl < 0:
        for group_codes in _DECIDING_GROUPS:
            for factor in factors:
                if factor["code"] in group_codes:
                    return factor
        return None
    for factor in factors:
        if factor["group"] == GROUP_AVOIDABLE:
            return factor
    return None


def _verdict_title(code: str, deciding: dict | None) -> str:
    """Tiêu đề verdict theo yếu tố quyết định, không trùng label."""
    if deciding is not None:
        title = _VERDICT_TITLES.get(deciding["code"])
        if title is not None:
            return title
    return _VERDICT_TITLES[code]


def _verdict_text(code: str, pnl: float, risk: float, detail: str, next_step: str) -> str:
    """Ba câu: kết quả bằng số, chi tiết yếu tố quyết định, việc nên làm lần sau."""
    multiple = _fmt(abs(pnl) / risk, 1) if risk else "0,0"
    if code == "flat":
        first = f"Kết quả gần như hòa vốn: {_fmt(pnl)} USD/oz ({multiple} lần rủi ro)."
    elif pnl < 0:
        first = f"Kết quả: lỗ {_fmt(abs(pnl))} USD/oz ({multiple} lần rủi ro)."
    else:
        first = f"Kết quả: lãi {_fmt(pnl)} USD/oz ({multiple} lần rủi ro)."
    return f"{first} {detail} {next_step}"


def explain_trade(payload: dict) -> dict:
    """Giải thích lệnh đã đóng; nến vào/ra phải có trong dữ liệu thật.

    `now` (tùy chọn) là giờ mở nến hiện tại của phiên phát lại: mọi diễn biến
    sau mốc này — tin chưa công bố, số thực tế chưa phát hành, nến tương lai —
    không được trả về. Không có `now` nghĩa là phiên đã kết thúc, trả đầy đủ.
    """
    timeframe = payload["timeframe"]
    side = payload["side"]
    entry_time = int(payload["entry_time"])
    exit_time = int(payload["exit_time"])
    entry = float(payload["entry"])
    exit_price = float(payload["exit"])
    sl = float(payload["sl"]) if payload.get("sl") is not None else None
    tp = float(payload["tp"]) if payload.get("tp") is not None else None
    reason = payload["reason"]
    now_raw = payload.get("now")
    now = int(now_raw) if now_raw is not None else None

    if exit_time < entry_time:
        raise ValueError("Giờ đóng lệnh phải sau hoặc bằng giờ vào lệnh.")
    if sl is not None and abs(entry - sl) < 1e-9:
        raise ValueError("Cắt lỗ không được trùng giá vào lệnh.")

    tf_sec = TF_SECONDS[timeframe]
    direction = 1 if side == "buy" else -1
    rows = market_data.real_rows(timeframe)
    if not rows:
        raise DataUnavailable(f"Chưa có dữ liệu giá XAU/USD cho khung {timeframe}.")

    entry_index = _bar_index_of(rows, timeframe, entry_time)
    exit_index = _bar_index_of(rows, timeframe, exit_time)
    if entry_index is None:
        raise ValueError("Nến vào lệnh không có trong dữ liệu.")
    if exit_index is None:
        raise ValueError("Nến đóng lệnh không có trong dữ liệu.")

    atr_series = _cached_atr(timeframe, rows)
    atr = atr_series[entry_index]
    if atr is None or atr <= 0:
        raise ValueError("Không đủ nến trước giờ vào lệnh để tính ATR14.")
    risk = abs(entry - sl) if sl is not None else 2.0 * atr
    pnl = direction * (exit_price - entry)
    winning = pnl > 0

    key_index, key_move = _find_key_bar(rows, entry_index, exit_index, direction, winning)
    key_bar = rows[key_index]
    key_range = key_bar[2] - key_bar[3]
    shock = _shock(rows, key_index)
    key_t = key_bar[0]

    key_news = context.calendar_between(key_t - NEWS_WINDOW_BEFORE, key_t + tf_sec - 1)
    key_events_items = _events_covering(key_t, tf_sec)
    impact3_news = [e for e in key_news if e.get("impact") == 3]
    if not impact3_news and shock is not None and shock >= 3:
        # Lịch MT5 xếp vài tin lớn (như biên bản họp Fed) ở mức vừa; nến giật mạnh thì vẫn tính.
        impact3_news = key_news
    has_key_news = bool(impact3_news or key_events_items)
    known_news = _known_big_news(entry_time, exit_time, key_t, tf_sec)

    e20, e50 = _ema_pair(rows, entry_index)
    factors: list[dict] = []
    verdict_details: dict[str, str] = {}
    verdict_next: dict[str, str] = {}
    holding_end = exit_time + tf_sec - 1

    def add(code: str, group: str, text: str, detail: str, next_step: str | None = None) -> None:
        factors.append({"code": code, "title": _factor_titles[code], "text": text, "group": group})
        verdict_details[code] = detail
        if next_step is not None:
            verdict_next[code] = next_step

    exit_open = rows[exit_index][1]
    prev_open = rows[exit_index - 1][0] if exit_index > 0 else None
    prev_close = rows[exit_index - 1][4] if exit_index > 0 else None

    def open_beyond_sl() -> bool:
        if sl is None or exit_index == 0:
            return False
        return exit_open < sl if direction > 0 else exit_open > sl

    # 1-2. gap khi mở phiên, chia cuối tuần/không cuối tuần.
    # Chỉ tính là gap khi giá mở lệch ít nhất 0.3·ATR so với giá đóng nến trước,
    # tránh gọi chênh vài xu là gap.
    weekend = prev_open is not None and exit_time - prev_open > 86400
    gap_size = abs(exit_open - prev_close) if prev_close is not None else 0.0
    if open_beyond_sl() and weekend:
        rest_hours = _fmt_hours(exit_time - prev_open)
        add(
            "weekend_gap",
            GROUP_AVOIDABLE,
            f"Lệnh của bạn giữ qua cuối tuần: nến đóng lệnh mở sau {rest_hours} nghỉ, giá mở "
            f"{_fmt(exit_open)} đã vượt cắt lỗ {_fmt(sl)}, nên lệnh khớp lệch so với kế hoạch.",
            f"Nến đóng lệnh mở sau {rest_hours} nghỉ cuối tuần, giá mở {_fmt(exit_open)} USD "
            f"đã vượt cắt lỗ {_fmt(sl)} USD nên lệnh bị khớp lệch so với kế hoạch.",
        )
    elif open_beyond_sl() and gap_size >= GAP_MIN_ATR * atr:
        add(
            "gap",
            GROUP_MARKET,
            f"Giá mở nến đóng lệnh ({_fmt(exit_open)} USD) đã vượt cắt lỗ {_fmt(sl)} USD của bạn "
            f"với khoảng trống {_fmt(gap_size)} USD so với giá đóng nến trước.",
            f"Giá mở nến đóng lệnh {_fmt(exit_open)} USD đã vượt cắt lỗ {_fmt(sl)} USD, lệch "
            f"{_fmt(gap_size)} USD so với giá đóng nến trước.",
        )

    # 3. Nến sốc trùng tin có lịch (impact 3) hoặc sự kiện bất ngờ (events.json).
    if shock is not None and shock >= 2 and has_key_news:
        visible_items = _public_events_items(key_events_items, now)
        rep = context.pick_key_event([*impact3_news, *(visible_items or key_events_items)])
        scheduled = bool(impact3_news)
        hidden_shock = not scheduled and _not_yet_public(rep, now)
        if hidden_shock:
            # Tin events.json chưa công bố tại mốc `now`: không được nêu flash/title,
            # kể bằng câu trung tính và hẹn mở khi phiên kết thúc.
            text = (
                f"Nến {context.local_time_str(key_t)} có biên độ {_fmt(key_range)} USD, gấp khoảng "
                f"{_fmt(shock, 1)} lần biên bình thường: giá chạy mạnh trước một tin lớn chưa "
                "công bố (sẽ mở khi phiên kết thúc). Nhiều khả năng đây là cú biến động vượt "
                "khỏi kế hoạch ban đầu của bạn."
            )
            detail = (
                f"Nến {context.local_time_str(key_t)} có biên độ {_fmt(key_range)} USD, gấp khoảng "
                f"{_fmt(shock, 1)} lần biên bình thường: giá chạy mạnh trước một tin lớn chưa "
                "công bố (sẽ mở khi phiên kết thúc)."
            )
            add("news_shock", GROUP_MARKET, text, detail, UNEXPECTED_NEWS_NEXT)
        else:
            numbers = context.actual_previous_str(rep)
            if _actual_not_public(rep, now):
                numbers = None
            numbers = f" {numbers}" if numbers else ""
            if not scheduled and _closed_before_reveal(key_t, tf_sec, rep):
                # Nến đóng trước khi tin ra công chúng: thị trường chỉ mới bàn tán trước tin.
                mention = f"thị trường bàn tán trước tin «{_event_label(rep)}»"
            else:
                word = "tin" if scheduled else "sự kiện"
                mention = f"{word} «{_event_label(rep)}»"
            # Tin có lịch thì khuyên xem lịch kinh tế; sự kiện bất ngờ thì chốt câu bảo vệ vốn.
            next_step = None if scheduled else UNEXPECTED_NEWS_NEXT
            tail = "Nhiều khả năng đây là cú biến động vượt khỏi kế hoạch ban đầu của bạn."
            add(
                "news_shock",
                GROUP_MARKET,
                f"Nến {context.local_time_str(key_t)} có biên độ {_fmt(key_range)} USD, gấp khoảng "
                f"{_fmt(shock, 1)} lần biên bình thường, và trùng thời điểm {mention}"
                f"{numbers}. {tail}",
                f"Nến {context.local_time_str(key_t)} có biên độ {_fmt(key_range)} USD, gấp khoảng "
                f"{_fmt(shock, 1)} lần biên bình thường, và trùng thời điểm {mention}"
                f"{numbers}.",
                next_step,
            )

    # 4. Tin lớn biết trước trùng nến then chốt.
    if shock is not None and shock >= 1.5 and known_news:
        event = context.pick_key_event(known_news)
        numbers = context.actual_previous_str(event)
        if _actual_not_public(event, now):
            numbers = None
        numbers = f" {numbers}" if numbers else ""
        gap_seconds = max(0, event["t"] - entry_time)
        event_title_str = context.event_title(event)
        event_time = context.local_time_str(event["t"])
        if winning:
            text = (
                f"Tin «{event_title_str}»{numbers} lúc {event_time} (giờ Việt Nam) trùng lúc giá "
                f"chạy thuận hướng lệnh của bạn — nhiều khả năng tin này đã đẩy giá theo hướng có "
                f"lợi, nhưng bạn đã đặt cược trước một tin chưa biết kết quả. Sự kiện này có sẵn "
                f"trong lịch kinh tế trước đó — bạn vào lệnh trước tin {_fmt_hours(gap_seconds)}."
            )
            detail = (
                f"Tin «{event_title_str}»{numbers} lúc {event_time} (giờ Việt Nam) trùng lúc giá "
                f"chạy thuận hướng lệnh của bạn, nhưng bạn đã đặt cược trước một tin chưa biết "
                f"kết quả."
            )
        else:
            text = (
                f"Tin «{event_title_str}»{numbers} lúc {event_time} (giờ Việt Nam) trùng nến giá "
                f"đi ngược hướng lệnh của bạn. Sự kiện này có sẵn trong lịch kinh tế trước đó — "
                f"bạn vào lệnh trước tin {_fmt_hours(gap_seconds)}."
            )
            detail = (
                f"Tin «{event_title_str}»{numbers} lúc {event_time} (giờ Việt Nam) có sẵn trong "
                f"lịch kinh tế trước khi bạn vào lệnh {_fmt_hours(gap_seconds)} và trùng nến giá "
                f"đi ngược hướng lệnh."
            )
        add("known_event", GROUP_AVOIDABLE, text, detail)
    # 5. Nến sốc mà kho tin không ghi nhận gì.
    if shock is not None and shock >= 3 and not key_news and not key_events_items:
        text = (
            f"Nến {context.local_time_str(key_t)} có biên độ {_fmt(key_range)} USD, gấp khoảng "
            f"{_fmt(shock, 1)} lần biên bình thường, nhưng kho tin không ghi nhận sự kiện nào "
            "trùng lúc đó."
        )
        add("unexplained_shock", GROUP_MARKET, text, text)

    # 6. Lệnh lỗ giá trôi ngược dần đúng lúc thị trường phản ứng với sự kiện bất ngờ
    # (events.json phủ nến then chốt) mà không tạo cú sốc tin (chưa có news_shock ở bước 3).
    if (
        pnl < 0
        and key_move > 0
        and key_events_items
        and not any(f["code"] == "news_shock" for f in factors)
    ):
        visible_items = _public_events_items(key_events_items, now)
        drift_event = context.pick_key_event(visible_items or key_events_items)
        hidden_drift = _not_yet_public(drift_event, now)
        if hidden_drift:
            # Tin chưa công bố tại mốc `now`: không nêu flash/title của nó.
            lead = "Giá chạy mạnh trước một tin lớn chưa công bố (sẽ mở khi phiên kết thúc)"
            lead_detail = lead
        elif _closed_before_reveal(key_t, tf_sec, drift_event):
            lead = f"Thị trường đang bàn tán trước tin «{_event_label(drift_event)}»"
            lead_detail = (
                f"Giá đi ngược dần hướng lệnh trong lúc thị trường bàn tán trước tin "
                f"«{_event_label(drift_event)}»"
            )
        else:
            lead = f"Thị trường đang phản ứng với sự kiện «{_event_label(drift_event)}»"
            lead_detail = (
                f"Giá đi ngược dần hướng lệnh trong lúc thị trường phản ứng với sự kiện "
                f"«{_event_label(drift_event)}»"
            )
        drift_word = "giảm" if direction > 0 else "tăng"
        jump = abs(key_bar[1] - rows[key_index - 1][4])
        # Giá mở cửa cách xa giá đóng trước đó (qua cuối tuần, qua giờ nghỉ): không phải trôi dần.
        jumped = jump >= 0.5 * key_move
        if jumped:
            lead_detail = lead_detail.replace("đi ngược dần hướng lệnh", "nhảy ngược hướng lệnh")
            ending = (
                f"giá mở cửa cách giá đóng trước đó {_fmt(jump)} USD, tức là nhảy qua một khoảng "
                "trống chứ không đi từng bước"
            )
        else:
            ending = "giá đi ngược dần chứ không có cú giật lớn"
        if hidden_drift:
            text = (
                f"{lead}: nến "
                f"{context.local_time_str(key_t)} {drift_word} {_fmt(key_move)} USD so với nến "
                "trước, ngược hướng lệnh của bạn."
            )
            detail = (
                f"{lead_detail}: nến {context.local_time_str(key_t)} {drift_word} "
                f"{_fmt(key_move)} USD so với nến trước."
            )
        else:
            text = (
                f"{lead}: nến "
                f"{context.local_time_str(key_t)} {drift_word} {_fmt(key_move)} USD so với nến "
                f"trước, ngược hướng lệnh của bạn — {ending}."
            )
            detail = (
                f"{lead_detail}: nến {context.local_time_str(key_t)} {drift_word} "
                f"{_fmt(key_move)} USD; {ending}."
            )
        add(
            "news_drift",
            GROUP_MARKET,
            text,
            detail,
            UNEXPECTED_NEWS_NEXT,
        )

    # 7. Không có cắt lỗ.
    if sl is None:
        add(
            "no_sl",
            GROUP_AVOIDABLE,
            f"Lệnh này không đặt cắt lỗ. Biến động bình thường ở khung {timeframe} khoảng "
            f"{_fmt(atr)} USD mỗi nến, nên khi giá đi ngược, mức lỗ có thể phình to bất ngờ.",
            f"Lệnh không có cắt lỗ nên mức lỗ không bị chặn, trong khi một nến ở khung "
            f"{timeframe} thường di chuyển khoảng {_fmt(atr)} USD.",
        )

    # 8. Ngược xu hướng ở cả hai khung.
    counter, tf_names = _counter_trend(timeframe, entry_time, atr, direction)
    if counter:
        if direction > 0:
            body = "Lúc bạn mua, giá đang trong xu hướng giảm"
            ema_note = "EMA20 nằm dưới EMA50"
        else:
            body = "Lúc bạn bán, giá đang trong xu hướng tăng"
            ema_note = "EMA20 nằm trên EMA50"
        text = f"{body} ở cả khung {tf_names} ({ema_note})."
        add("counter_trend", GROUP_AVOIDABLE, text, text)

    # 9. Cắt lỗ quá chặt so với biến động bình thường.
    if sl is not None and risk < 0.995 * atr:
        tight_ratio = _fmt(risk / atr, 1)
        add(
            "tight_sl",
            GROUP_AVOIDABLE,
            f"Cắt lỗ của bạn cách giá vào {_fmt(risk)} USD/oz, chỉ bằng {tight_ratio} lần biến "
            f"động bình thường (ATR14 = {_fmt(atr)} USD). Nhiều khả năng nhiễu thông thường đã "
            "đủ để quét cắt lỗ trước khi kịch bản kịp diễn ra.",
            f"Cắt lỗ chỉ cách giá vào {_fmt(risk)} USD/oz, bằng {tight_ratio} lần biến động bình "
            f"thường (ATR14 = {_fmt(atr)} USD), nên nhiễu thông thường đã đủ để quét nó.",
        )

    # 10. Đuổi giá: vào xa EMA20 quá 2.5A.
    chase_gap = direction * (entry - e20) if e20 is not None else 0.0
    if e20 is not None and chase_gap >= 2.5 * atr:
        chase_ratio = _fmt(chase_gap / atr, 1)
        add(
            "chase",
            GROUP_AVOIDABLE,
            f"Khi bạn vào lệnh, giá đã cách EMA20 khoảng {_fmt(chase_gap)} USD về hướng lệnh — "
            f"tương đương {chase_ratio} lần biến động bình thường, dấu hiệu bạn vào sau khi giá "
            "đã chạy xa.",
            f"Khi bạn vào lệnh, giá đã cách EMA20 khoảng {_fmt(chase_gap)} USD theo hướng lệnh, "
            f"tương đương {chase_ratio} lần biến động bình thường.",
        )

    # 11. R:R mỏng hơn 1.
    if sl is not None and tp is not None and abs(tp - entry) / risk < 1:
        add(
            "poor_rr",
            GROUP_INFO,
            f"Lãi mục tiêu {_fmt(abs(tp - entry))} USD/oz nhỏ hơn mức rủi ro {_fmt(risk)} USD/oz "
            f"(tỷ lệ R:R khoảng {_fmt(abs(tp - entry) / risk, 1)}).",
            "",
        )

    # 12. Thua vì SL nhưng sau đó giá đi tới mục tiêu. Chỉ tính khi phiên đã kết
    # thúc: phép nhìn này dùng các nến SAU khi thoát lệnh (tương lai của phiên).
    if reason == "sl" and pnl < 0 and sl is not None and now is None:
        target = tp if tp is not None else entry + direction * 1.0 * risk
        hit, bars = _target_hit(rows, exit_index, direction, target)
        if hit:
            overshot = 0.0
            for row in rows[exit_index : exit_index + 1 + bars]:
                overshot = max(overshot, (sl - row[3]) if direction > 0 else (row[2] - sl))
            add(
                "swept_then_right",
                GROUP_INFO,
                f"Hướng đọc của bạn đúng nhưng điểm cắt lỗ nằm trong vùng nhiễu: sau khi quét "
                f"cắt lỗ, giá đi quá mức cắt lỗ thêm tối đa {_fmt(overshot)} USD/oz rồi mới quay "
                f"lại tới mục tiêu sau {bars} nến. Chuyện này hay gặp và không phải lý do để "
                "bỏ cắt lỗ.",
                "",
            )
    # Lệnh lỗ không có yếu tố thị trường/có thể tránh nào: thua bình thường.
    if pnl < 0 and not any(f["group"] in (GROUP_MARKET, GROUP_AVOIDABLE) for f in factors):
        holding_impact3 = [
            e for e in context.calendar_between(entry_time, holding_end) if e.get("impact") == 3
        ]
        holding_items = _public_events_items(context.news_between(entry_time, holding_end), now)
        at_key = impact3_news + _public_events_items(key_events_items, now)
        loss = f"{_fmt(abs(pnl))} USD/oz ngược hướng lệnh, thuộc nhịp biến động thông thường."
        if not at_key and not holding_impact3 and not holding_items:
            add(
                "normal_noise",
                GROUP_NORMAL,
                f"Không có tin hay lỗi kỹ thuật rõ ràng: giá đi {_fmt(abs(pnl))} USD/oz ngược "
                "hướng lệnh, thuộc nhịp biến động thông thường của thời điểm này.",
                f"Giá đi {_fmt(abs(pnl))} USD/oz ngược hướng lệnh mà không kèm tin bất thường hay "
                "lỗi vào lệnh nào — thuộc nhịp biến động thông thường.",
            )
        else:
            rep = context.pick_key_event(at_key or holding_impact3 + holding_items)
            label = _event_label(rep)
            word = "tin" if rep.get("code") else "sự kiện"
            if at_key:
                text = (
                    f"Có {word} «{label}» trùng nến {context.local_time_str(key_t)} nhưng biến "
                    f"động khi đó chưa vượt xa mức bình thường: giá đi {loss}"
                )
                detail = (
                    f"Có {word} «{label}» trùng nến giá đi ngược mạnh nhất nhưng biến động chưa "
                    f"vượt xa mức bình thường: giá đi {loss}"
                )
            else:
                text = (
                    f"Có {word} «{label}» trong lúc bạn giữ lệnh nhưng không trùng lúc giá đi "
                    f"ngược mạnh nhất: giá đi {loss}"
                )
                detail = (
                    f"Có {word} «{label}» trong lúc giữ lệnh nhưng không trùng lúc giá đi ngược "
                    f"mạnh nhất: giá đi {loss}"
                )
            add("normal_noise", GROUP_NORMAL, text, detail)

    # Kết luận theo đúng thứ tự ưu tiên trong hợp đồng.
    codes = {f["code"] for f in factors}
    groups = {f["group"] for f in factors}
    if abs(pnl) < 0.05 * risk:
        code = "flat"
    elif pnl < 0:
        if codes & {"weekend_gap", "known_event", "no_sl"}:
            code = "avoidable"
        elif codes & {"news_shock", "gap", "unexplained_shock", "news_drift"}:
            code = "market"
        elif codes & {"counter_trend", "tight_sl", "chase"}:
            code = "avoidable"
        else:
            code = "normal"
    elif GROUP_AVOIDABLE in groups:
        code = "lucky_win"
    else:
        code = "good_win"

    deciding = _deciding_factor(code, pnl, risk, factors)
    if deciding is not None:
        detail = verdict_details.get(deciding["code"], "")
        next_step = verdict_next.get(deciding["code"]) or _NEXT_STEP.get(deciding["code"], "")
    elif code == "flat":
        detail = (
            f"Giá chỉ đi {_fmt(abs(pnl))} USD/oz trước khi lệnh đóng, tương đương "
            f"{_fmt(abs(pnl) / risk, 1)} lần rủi ro."
        )
        next_step = _NEXT_STEP["flat"]
    else:  # good_win: không có yếu tố quyết định nào
        detail = "Giá đi đúng hướng như kịch bản và cách vào lệnh không có lỗi nào được ghi nhận."
        next_step = _NEXT_STEP["good_win"]

    verdict = {
        "code": code,
        "label": VERDICT_LABELS[code],
        "title": _verdict_title(code, deciding),
        "text": _verdict_text(code, pnl, risk, detail, next_step),
    }

    holding_events = context.calendar_between(entry_time, holding_end)
    events = sorted(
        (context.calendar_item(e, timeframe) for e in holding_events),
        key=lambda item: (-(item["impact"] or 0), abs(item["t"] - key_t)),
    )[:12]
    if now is not None:
        # Lịch kinh tế có giờ phát hành sau mốc `now`: số thực tế chưa được công bố.
        for item in events:
            if item["t"] > now:
                item["actual"] = None
    news = _public_events_items(context.news_between(entry_time, holding_end), now)
    entry_day = market_data.iso_from_ts(entry_time)[:10]
    lessons: list[str] = []
    for f in factors:
        for lesson_id in FACTOR_LESSONS.get(f["code"], []):
            if lesson_id not in lessons:
                lessons.append(lesson_id)

    after_target = tp if tp is not None else entry + direction * 1.0 * risk
    base = None
    if sl is not None and tp is not None:
        base = base_rate(timeframe, direction, abs(entry - sl) / atr, abs(tp - entry) / atr)

    return {
        "verdict": verdict,
        "factors": factors,
        "key_bar": {
            "t": key_t,
            "range": round(key_range, 2),
            "shock": round(shock, 2) if shock is not None else None,
            "move": round(key_move, 2),
        },
        "events": events,
        "news": news,
        "macro": context.macro_at(entry_day),
        # `after` nhìn các nến sau khi thoát lệnh: chỉ trả khi phiên đã kết thúc.
        "after": (
            None
            if now is not None
            else _after_stats(rows, exit_index, direction, exit_price, risk, after_target)
        ),
        "base_rate": base,
        "coverage": context.calendar_coverage(),
        "lessons": lessons,
    }
