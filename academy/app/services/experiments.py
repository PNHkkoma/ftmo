"""Phép thử kiểm chứng kho huyền thoại trên dữ liệu thật (D1, H1, vĩ mô).

Mỗi phép thử trả {title, rows:[{label,value}], conclusion}; conclusion viết theo
số tính ra và trung thực cả khi dữ liệu không ủng hộ bài học. Kết quả được cache
theo mtime dữ liệu để tính lại chỉ khi file đổi.
"""

import math
from bisect import bisect_left
from datetime import datetime, timezone
from pathlib import Path

from app.config import get_settings
from app.services import context, indicators, market_data

DAY = 86400
YEAR_SECONDS = 365.25 * DAY
TWO_YEARS_SECONDS = 2 * 365 * DAY
# Mốc 2011-01-01 UTC cho các phép thử quanh đỉnh 2011.
EPOCH_2011 = 1293840000
ELECTION_2016 = "2016-11-08"
LEVERAGES = (20, 50, 100)
# Giới hạn mẫu và số nến nhìn phía trước của phép thử cắt lỗ trên H1.
CAT_LO_MAX_SAMPLES = 2000
CAT_LO_CAP = 500
# Nến D1 có `t` là giờ mở phiên (21:00/22:00 UTC của hôm trước) nên ngày phiên
# = ngày UTC của t cộng 3 giờ: cả hai giờ mở đều được đẩy sang hôm sau.
SESSION_SHIFT = 3 * 3600


def _day(ts: int) -> str:
    """Ngày phiên của nến (ngày UTC của t + 3 giờ), dạng "YYYY-MM-DD"."""
    return datetime.fromtimestamp(int(ts) + SESSION_SHIFT, tz=timezone.utc).strftime("%Y-%m-%d")


def _date_vi(day_iso: str) -> str:
    """Ngày "YYYY-MM-DD" in ra dạng dd/mm/yyyy cho người Việt."""
    return f"{day_iso[8:10]}/{day_iso[5:7]}/{day_iso[0:4]}"


def _day_vi(ts: int) -> str:
    return _date_vi(_day(ts))


def _month_vi(month_iso: str) -> str:
    """Tháng "YYYY-MM" in ra dạng mm/yyyy."""
    return f"{month_iso[5:7]}/{month_iso[0:4]}"


def _num(value, digits=2):
    """Số kiểu Việt Nam (dấu phẩy thập phân); None → "không có"."""
    if value is None:
        return "không có"
    text = f"{float(value):,.{digits}f}"
    return text.replace(",", "\x00").replace(".", ",").replace("\x00", ".")


def _pct(value, digits=1):
    if value is None:
        return "không có"
    return _num(value, digits) + "%"


def _d1() -> list[tuple]:
    rows = market_data.real_rows("D1")
    if not rows:
        raise market_data.DataUnavailable("Chưa có dữ liệu giá ngày (D1) để tính phép thử.")
    return rows


def _h1() -> list[tuple]:
    rows = market_data.real_rows("H1")
    if not rows:
        raise market_data.DataUnavailable("Chưa có dữ liệu giá H1 để tính phép thử.")
    return rows


def _true_ranges(rows: list[tuple]) -> list[float]:
    out = []
    prev_close = None
    for row in rows:
        high, low, close = float(row[2]), float(row[3]), float(row[4])
        if prev_close is None:
            out.append(high - low)
        else:
            out.append(max(high - low, abs(high - prev_close), abs(low - prev_close)))
        prev_close = close
    return out


def _wilder_atr(rows: list[tuple], period: int = 14) -> list[float | None]:
    """ATR kiểu Wilder tính trực tiếp trên tuple nến (không cần dựng dict)."""
    trs = _true_ranges(rows)
    out: list[float | None] = [None] * len(rows)
    if len(rows) <= period:
        return out
    current = sum(trs[:period]) / period
    out[period - 1] = current
    for i in range(period, len(rows)):
        current = (current * (period - 1) + trs[i]) / period
        out[i] = current
    return out


# ---------------------------------------------------------------------------
# 1) sma200 — giữ liên tục so với lọc SMA200
# ---------------------------------------------------------------------------


def compute_sma200(rows: list[tuple]) -> dict:
    closes = [float(row[4]) for row in rows]
    sma = indicators.sma(closes, 200)
    start = next((i for i, value in enumerate(sma) if value is not None), None)
    if start is None or start >= len(rows) - 2:
        raise ValueError("Không đủ 200 nến ngày để tính SMA200.")

    def run(always: bool) -> tuple[float, float, int]:
        equity, peak, mdd = 1.0, 1.0, 0.0
        trips, in_pos = 0, False
        for i in range(start, len(rows) - 1):
            pos = 1 if always or closes[i] > sma[i] else 0
            if pos:
                equity *= closes[i + 1] / closes[i]
            if pos and not in_pos:
                trips += 1
            in_pos = bool(pos)
            peak = max(peak, equity)
            mdd = max(mdd, 1 - equity / peak)
        return (equity - 1) * 100, mdd * 100, trips

    total_a, mdd_a, _ = run(True)
    total_b, mdd_b, trips = run(False)
    span = f"{_day_vi(rows[start][0])} → {_day_vi(rows[-1][0])}"
    rows_out = [
        {"label": "Khoảng tính", "value": span},
        {"label": "Giữ liên tục: tổng lời", "value": _pct(total_a)},
        {"label": "Giữ liên tục: sụt giảm tối đa", "value": _pct(-mdd_a)},
        {"label": "Chỉ giữ khi trên SMA200: tổng lời", "value": _pct(total_b)},
        {"label": "Chỉ giữ khi trên SMA200: sụt giảm tối đa", "value": _pct(-mdd_b)},
        {"label": "Chỉ giữ khi trên SMA200: số lần ra vào", "value": _num(trips, 0)},
    ]
    defended = mdd_b < mdd_a
    if total_b > total_a and defended:
        conclusion = (
            f"Từ {span}, quy tắc chỉ giữ vàng khi giá đóng trên SMA200 vừa cho tổng lời cao hơn "
            f"({_pct(total_b)} so với {_pct(total_a)}) vừa làm sụt giảm tối đa nhỏ hơn rõ rệt "
            f"({_pct(-mdd_b)} so với {_pct(-mdd_a)}). Trên giai đoạn này dữ liệu ủng hộ bài học "
            "của Paul Tudor Jones ở cả hai mặt: kiếm nhiều hơn và đau ít hơn."
        )
    elif total_b > total_a:
        conclusion = (
            f"Từ {span}, quy tắc SMA200 cho tổng lời {_pct(total_b)} so với {_pct(total_a)} khi "
            f"giữ liên tục, nhưng sụt giảm tối đa {_pct(-mdd_b)} so với {_pct(-mdd_a)} — phần "
            "phòng thủ của bài học Paul Tudor Jones không được dữ liệu này ủng hộ, chỉ phần "
            "lọc xu hướng là có lời hơn."
        )
    elif defended:
        conclusion = (
            f"Từ {span}, quy tắc chỉ giữ khi giá đóng trên SMA200 cho tổng lời {_pct(total_b)}, "
            f"ít hơn một chút so với {_pct(total_a)} khi giữ liên tục — NHƯNG sụt giảm tối đa "
            f"chỉ {_pct(-mdd_b)}, nhỏ hơn rõ rệt so với {_pct(-mdd_a)}. Bài học của Paul Tudor "
            "Jones là phòng thủ nên đúng ở phần giảm đau: đường vốn ít bị hủy hoại hơn. Nhưng "
            "nếu kỳ vọng quy tắc này giúp kiếm NHIỀU hơn thì dữ liệu nói ngược lại."
        )
    else:
        conclusion = (
            f"Từ {span}, quy tắc SMA200 chỉ cho {_pct(total_b)} so với {_pct(total_a)} khi giữ "
            f"liên tục, và sụt giảm tối đa {_pct(-mdd_b)} so với {_pct(-mdd_a)} — không có lợi "
            "cả hai mặt. Trên giai đoạn này dữ liệu KHÔNG ủng hộ quy tắc — đúng như phần lưu ý: "
            "SMA200 phản ứng chậm, giá đi ngang thì tín hiệu ra vào liên tục và kém hiệu quả."
        )
    return {
        "title": "Đường trung bình 200 ngày: giữ liên tục hay có chọn lọc?",
        "rows": rows_out,
        "conclusion": conclusion,
    }


# ---------------------------------------------------------------------------
# 2) dot_pha_20 — phá vỡ 20 ngày kiểu Rùa; 4) chuoi_thua tái dùng lệnh ở đây
# ---------------------------------------------------------------------------


def _dot_trades(rows: list[tuple]) -> list[float]:
    """Danh sách R của hệ thống mua/bán phá vỡ 20 ngày, SL 2N, thoát theo 10 ngày."""
    highs = [float(row[2]) for row in rows]
    lows = [float(row[3]) for row in rows]
    closes = [float(row[4]) for row in rows]
    trs = _true_ranges(rows)
    trades: list[float] = []
    entry = None
    for i in range(20, len(rows)):
        if entry is not None:
            risk = 2 * entry["n"]
            exit_price = None
            if entry["side"] == 1:
                if lows[i] <= entry["sl"]:
                    exit_price = entry["sl"]
                elif closes[i] < min(lows[i - 10 : i]):
                    exit_price = closes[i]
            else:
                if highs[i] >= entry["sl"]:
                    exit_price = entry["sl"]
                elif closes[i] > max(highs[i - 10 : i]):
                    exit_price = closes[i]
            if exit_price is not None:
                trades.append(entry["side"] * (exit_price - entry["entry"]) / risk)
                entry = None
        if entry is None:
            n = sum(trs[i - 19 : i + 1]) / 20 if i >= 19 else None
            if not n or n <= 0:
                continue
            if closes[i] > max(highs[i - 20 : i]):
                entry = {"side": 1, "entry": closes[i], "sl": closes[i] - 2 * n, "n": n}
            elif closes[i] < min(lows[i - 20 : i]):
                entry = {"side": -1, "entry": closes[i], "sl": closes[i] + 2 * n, "n": n}
    if entry is not None:
        # Lệnh cuối chưa đóng: tính đóng ở giá đóng ngày cuối để không bỏ sót.
        trades.append(entry["side"] * (closes[-1] - entry["entry"]) / (2 * entry["n"]))
    return trades


def _losing_streak(rs: list[float]) -> list[float]:
    streak: list[float] = []
    current: list[float] = []
    for value in rs:
        if value < 0:
            current.append(value)
            if len(current) > len(streak):
                streak = list(current)
        else:
            current = []
    return streak


def compute_dot_pha_20(rows: list[tuple]) -> dict:
    trades = _dot_trades(rows)
    if not trades:
        raise ValueError("Không tìm thấy lệnh phá vỡ 20 ngày nào trong dữ liệu.")
    wins = [r for r in trades if r > 0]
    losses = [r for r in trades if r <= 0]
    win_pct = len(wins) / len(trades) * 100
    avg_win = sum(wins) / len(wins) if wins else 0.0
    avg_loss = sum(losses) / len(losses) if losses else 0.0
    streak = _losing_streak(trades)
    rows_out = [
        {"label": "Số lệnh", "value": _num(len(trades), 0)},
        {"label": "Tỷ lệ thắng", "value": _pct(win_pct)},
        {"label": "R trung bình lệnh thắng", "value": "+" + _num(avg_win) + " R"},
        {"label": "R trung bình lệnh thua", "value": _num(avg_loss) + " R"},
        {"label": "Tổng R", "value": _num(sum(trades)) + " R"},
        {"label": "Chuỗi thua dài nhất", "value": _num(len(streak), 0) + " lệnh"},
    ]
    if sum(trades) > 0:
        conclusion = (
            f"Sau {len(trades)} lệnh, hệ thống thắng {_pct(win_pct)} lệnh nhưng lệnh thắng "
            f"trung bình +{_num(avg_win)} R so với {_num(avg_loss)} R của lệnh thua, tổng "
            f"{_num(sum(trades))} R. Đúng như cách nói của nhóm Rùa: thua nhiều hơn thắng "
            "nhưng sống nhờ vài lệnh thắng lớn."
        )
    else:
        conclusion = (
            f"Sau {len(trades)} lệnh, hệ thống chỉ thắng {_pct(win_pct)} và tổng "
            f"{_num(sum(trades))} R. Trên riêng thị trường vàng trong giai đoạn này, bộ quy tắc "
            "phá vỡ 20 ngày KHÔNG tự sinh lời — hệ thống theo xu hướng cần nhiều thị trường và "
            "kỷ luật rất dài hơi, không phải công thức thắng ngay."
        )
    return {
        "title": "Phá vỡ 20 ngày theo phong cách Rùa",
        "rows": rows_out,
        "conclusion": conclusion,
    }


def compute_chuoi_thua(rows: list[tuple]) -> dict:
    trades = _dot_trades(rows)
    streak = _losing_streak(trades)
    if not streak:
        raise ValueError("Không có chuỗi lệnh thua nào để tính.")

    def remain(risk_pct: float) -> float:
        capital = 1.0
        for r in streak:
            capital *= 1 + risk_pct * r / 100
        return capital * 100

    remain_1, remain_5, remain_10 = remain(1), remain(5), remain(10)
    total_r = sum(streak)
    rows_out = [
        {"label": "Chuỗi thua dài nhất", "value": f"{len(streak)} lệnh, tổng {_num(total_r)} R"},
        {"label": "Rủi ro 1%/lệnh: còn lại", "value": _pct(remain_1)},
        {"label": "Rủi ro 5%/lệnh: còn lại", "value": _pct(remain_5)},
        {"label": "Rủi ro 10%/lệnh: còn lại", "value": _pct(remain_10)},
    ]
    conclusion = (
        f"Chuỗi thua dài nhất của hệ thống là {len(streak)} lệnh liên tiếp, mất tổng "
        f"{_num(total_r)} R. Nếu mỗi lệnh rủi ro 1% vốn, tài khoản còn {_pct(remain_1)}; "
        f"rủi ro 5% còn {_pct(remain_5)}; rủi ro 10% chỉ còn {_pct(remain_10)}. Cùng một chuỗi "
        "thua, khối lượng mỗi lệnh quyết định bạn sống sót hay rời thị trường — số liệu này "
        "ủng hộ Bruce Kovner và Mark Douglas."
    )
    return {
        "title": "Chuỗi thua dài nhất và sức chịu đựng của tài khoản",
        "rows": rows_out,
        "conclusion": conclusion,
    }


# ---------------------------------------------------------------------------
# 3) cat_lo — cắt lỗ 1,5A có giúp tránh lỗ 3A?
# ---------------------------------------------------------------------------


def _after_15a(lows, highs, j0, entry, atr, side, cap):
    """Sau khi đã chạm -1,5A: True nếu chạm -3A trước khi về hòa vốn.

    Tính bảo thủ: trong cùng một nến chạm cả hai mức thì tính là chạm -3A trước.
    """
    stop3 = entry - side * 3 * atr
    for j in range(j0, min(j0 + cap, len(lows))):
        if side == 1:
            if lows[j] <= stop3:
                return True
            if highs[j] >= entry:
                return False
        else:
            if highs[j] >= stop3:
                return True
            if lows[j] <= entry:
                return False
    return False


def _touch_at(lows, highs, j0, entry, atr, side, mult, cap):
    """Nến đầu tiên chạm mức -mult·A tính từ j0 (ưu tiên mức sâu trong cùng nến).

    Về hòa vốn trước khi chạm mức đó thì trả None. Cùng một nến chạm cả hai mức
    thì tính mức sâu trước (bảo thủ).
    """
    stop = entry - side * mult * atr
    for j in range(j0, min(j0 + cap, len(lows))):
        if side == 1:
            if lows[j] <= stop:
                return j
            if highs[j] >= entry:
                return None
        else:
            if highs[j] >= stop:
                return j
            if lows[j] <= entry:
                return None
    return None


def compute_cat_lo(rows: list[tuple]) -> dict:
    lo = bisect_left([row[0] for row in rows], market_data.PRACTICE_START)
    rows = rows[lo:]
    if len(rows) < 60:
        raise ValueError("Không đủ dữ liệu H1 để thử cắt lỗ.")
    closes = [float(row[4]) for row in rows]
    lows = [float(row[3]) for row in rows]
    highs = [float(row[2]) for row in rows]
    atrs = _wilder_atr(rows, 14)
    step = max(1, len(rows) // CAT_LO_MAX_SAMPLES)
    hits = recovered = 0
    deep3 = deep6 = 0
    side = 1
    for i in range(14, len(rows) - CAT_LO_CAP, step):
        atr = atrs[i]
        if not atr or atr <= 0:
            continue
        entry = closes[i]
        stop15 = entry - side * 1.5 * atr
        hit_at = None
        for j in range(i + 1, min(i + CAT_LO_CAP, len(rows))):
            touched = lows[j] <= stop15 if side == 1 else highs[j] >= stop15
            if touched:
                hit_at = j
                break
        if hit_at is None:
            side = -side
            continue
        touch3 = _touch_at(lows, highs, hit_at, entry, atr, side, 3.0, CAT_LO_CAP)
        if touch3 is not None:
            hits += 1
            deep3 += 1
            if _touch_at(lows, highs, touch3, entry, atr, side, 6.0, CAT_LO_CAP) is not None:
                deep6 += 1
        else:
            recovered += 1
        side = -side
    total = hits + recovered
    if not total:
        raise ValueError("Không có mẫu lỗ 1,5A nào đủ điều kiện để thống kê.")
    pct3 = hits / total * 100
    pct6 = deep6 / deep3 * 100 if deep3 else None
    rows_out = [
        {"label": "Số mẫu từng lỗ 1,5A", "value": _num(total, 0)},
        {"label": "Đi tiếp tới lỗ 3A trước khi về hòa vốn", "value": _pct(pct3)},
        {"label": "Về hòa vốn trước", "value": _pct(100 - pct3)},
        {"label": "Số mẫu đi tiếp tới lỗ 3A", "value": _num(deep3, 0)},
        {
            "label": "Trong số đã lỗ 3A: đi tiếp tới lỗ 6A trước khi về hòa vốn",
            "value": _pct(pct6) if pct6 is not None else "không có mẫu",
        },
        {
            "label": "Lỗ 6A tương đương bao nhiêu tài khoản",
            "value": "4% khi rủi ro 1% ở mức 1,5A",
        },
        {
            "label": "Cách tính",
            "value": (
                "mẫu vào cách đều trên H1 từ 2013, cả hai chiều; "
                "cùng nến chạm cả hai mức thì tính về phía mức sâu hơn"
            ),
        },
    ]
    keep = "Không cắt lỗ nghĩa là đổi nhiều lần thoát nhẹ lấy một lần mất lớn."
    if pct3 >= 50:
        conclusion = (
            f"Trong {total} mẫu vào lỗ rồi thủng 1,5A, {_pct(pct3)} đi tiếp tới mức -3A trước "
            f"khi quay về hòa vốn, và trong số đó {_pct(pct6)} còn lỗ tiếp tới -6A — tức 4% "
            f"tài khoản nếu 1,5A là 1% rủi ro. {keep} Số liệu ủng hộ câu nói của Ed Seykota "
            "về cắt lỗ."
        )
    else:
        conclusion = (
            f"Trong {total} mẫu vào lỗ rồi thủng 1,5A, hơn nửa ({_pct(100 - pct3)}) quay về hòa "
            "vốn trước khi lỗ tới 3A — đó chính là cái bẫy khiến người ta quen gồng lỗ: lần nào "
            f"cũng thấy 'thoát được'. Nhưng phần còn lại ({_pct(pct3)}) lỗ gấp đôi tới -3A, và "
            f"trong số đó {_pct(pct6)} tiếp tục lỗ gấp bốn tới -6A, tương đương 4% tài khoản khi "
            f"1,5A là 1% rủi ro. {keep}"
        )
    return {
        "title": "Cắt lỗ 1,5 ATR có giúp tránh lỗ 3 ATR?",
        "rows": rows_out,
        "conclusion": conclusion,
    }


# ---------------------------------------------------------------------------
# 5) ngay_tot_nhat — bỏ lỡ 10 ngày tăng mạnh nhất
# ---------------------------------------------------------------------------


def compute_ngay_tot_nhat(rows: list[tuple]) -> dict:
    times = [row[0] for row in rows]
    i0 = bisect_left(times, EPOCH_2011)
    if i0 >= len(rows) - 1:
        raise ValueError("Không có dữ liệu đủ dài từ 2011 để tính.")
    returns = [(i, rows[i][4] / rows[i - 1][4] - 1) for i in range(i0 + 1, len(rows))]
    total = math.prod(1 + r for _, r in returns) - 1
    top = sorted(returns, key=lambda item: item[1], reverse=True)[:10]
    skip = {i for i, _ in top}
    total_ex = math.prod(1 + r for i, r in returns if i not in skip) - 1
    best_day = max(returns, key=lambda item: item[1])
    rows_out = [
        {"label": "Giữ liên tục từ 2011", "value": _pct(total * 100)},
        {"label": "Bỏ lỡ 10 ngày tăng mạnh nhất", "value": _pct(total_ex * 100)},
        {
            "label": "Ngày tăng mạnh nhất",
            "value": f"{_day_vi(times[best_day[0]])} ({_pct(best_day[1] * 100)})",
        },
    ]
    if total_ex < total:
        conclusion = (
            f"Giữ liên tục từ 2011 cho {_pct(total * 100)}; bỏ lỡ đúng 10 ngày tăng mạnh nhất, "
            f"tổng lời chỉ còn {_pct(total_ex * 100)}. Phần lớn lời của vàng đến từ rất ít ngày "
            "hiếm hoi — vì vậy 'ngồi yên' với vị thế đúng (bài học của Jesse Livermore) quan "
            "trọng hơn tìm đúng ngày."
        )
    else:
        conclusion = (
            f"Trên giai đoạn này, bỏ lỡ 10 ngày tăng mạnh nhất vẫn cho {_pct(total_ex * 100)} so "
            f"với {_pct(total * 100)} khi giữ liên tục — dữ liệu không ủng hộ câu nói rằng chỉ "
            "vài ngày quyết định tất cả; điều đó phụ thuộc giai đoạn thị trường."
        )
    return {
        "title": "Bỏ lỡ 10 ngày tăng mạnh nhất thì sao?",
        "rows": rows_out,
        "conclusion": conclusion,
    }


# ---------------------------------------------------------------------------
# 6) sut_giam — sụt giảm lớn nhất
# ---------------------------------------------------------------------------


def compute_sut_giam(rows: list[tuple]) -> dict:
    closes = [float(row[4]) for row in rows]
    peak, peak_i, best_dd, trough_i, dd_peak_i = closes[0], 0, 0.0, 0, 0
    for i, close in enumerate(closes):
        if close > peak:
            peak, peak_i = close, i
        dd = 1 - close / peak
        if dd > best_dd:
            best_dd, trough_i, dd_peak_i = dd, i, peak_i
    needed = best_dd / (1 - best_dd) * 100 if best_dd < 1 else None
    recover_i = next(
        (j for j in range(trough_i + 1, len(rows)) if closes[j] >= closes[dd_peak_i]), None
    )
    recover_days = (rows[recover_i][0] - rows[trough_i][0]) / DAY if recover_i else None
    rows_out = [
        {
            "label": "Bắt đầu rơi từ đỉnh",
            "value": f"{_num(closes[dd_peak_i])} USD ngày {_day_vi(rows[dd_peak_i][0])}",
        },
        {
            "label": "Chạm đáy",
            "value": f"{_num(closes[trough_i])} USD ngày {_day_vi(rows[trough_i][0])}",
        },
        {"label": "Độ sâu", "value": _pct(-best_dd * 100)},
        {"label": "Cần hồi để về đỉnh cũ", "value": _pct(needed)},
        {
            "label": "Số ngày lấy lại đỉnh cũ",
            "value": (
                _num(recover_days, 0)
                if recover_days is not None
                else f"chưa lấy lại được tính tới {_day_vi(rows[-1][0])}"
            ),
        },
    ]
    if recover_days is not None:
        conclusion = (
            f"Đợt giảm sâu nhất của vàng trong dữ liệu bắt đầu {_day_vi(rows[dd_peak_i][0])}, "
            f"chạm đáy {_day_vi(rows[trough_i][0])} với độ sâu {_pct(-best_dd * 100)}. "
            f"Từ đáy cần tăng {_pct(needed)} mới về đỉnh cũ, và mất {_num(recover_days, 0)} ngày "
            "— con số John Paulson trả giá sau 2013."
        )
    else:
        conclusion = (
            f"Đợt giảm sâu nhất bắt đầu {_day_vi(rows[dd_peak_i][0])}, "
            f"chạm đáy {_day_vi(rows[trough_i][0])} "
            f"với độ sâu {_pct(-best_dd * 100)}; cần tăng {_pct(needed)} để về đỉnh cũ và tính tới "
            f"{_day_vi(rows[-1][0])} giá vẫn chưa lấy lại được. Lỗ sâu thì đường hồi rất dài."
        )
    return {"title": "Sụt giảm lớn nhất của vàng", "rows": rows_out, "conclusion": conclusion}


# ---------------------------------------------------------------------------
# 7) mua_dinh_2011 — mua đỉnh thì sao
# ---------------------------------------------------------------------------


def _peak_2011(rows: list[tuple]) -> tuple[int, float]:
    indices = [i for i, row in enumerate(rows) if _day(row[0]).startswith("2011")]
    if not indices:
        raise ValueError("Không có dữ liệu năm 2011 để tìm đỉnh.")
    peak_i = max(indices, key=lambda i: float(rows[i][4]))
    return peak_i, float(rows[peak_i][4])


def compute_mua_dinh_2011(rows: list[tuple]) -> dict:
    peak_i, peak = _peak_2011(rows)
    if peak_i >= len(rows) - 1:
        raise ValueError("Chưa có dữ liệu sau đỉnh 2011 để tính.")
    after = [float(row[4]) for row in rows[peak_i + 1 :]]
    trough = min(after)
    loss = (trough / peak - 1) * 100
    trough_i = peak_i + 1 + after.index(trough)
    be_i = next((j for j in range(peak_i + 1, len(rows)) if float(rows[j][4]) >= peak), None)
    years = (rows[be_i][0] - rows[peak_i][0]) / YEAR_SECONDS if be_i else None
    last_close = float(rows[-1][4])
    rows_out = [
        {
            "label": "Giá mua (đỉnh 2011)",
            "value": f"{_num(peak)} USD ngày {_day_vi(rows[peak_i][0])}",
        },
        {
            "label": "Lỗ sâu nhất",
            "value": f"{_pct(loss)} (còn {_num(trough)} USD ngày {_day_vi(rows[trough_i][0])})",
        },
        {
            "label": "Số năm chờ hòa vốn",
            "value": _num(years, 1)
            if years is not None
            else f"chưa, tính tới {_day_vi(rows[-1][0])}",
        },
        {
            "label": "Giá đóng mới nhất",
            "value": f"{_num(last_close)} USD ngày {_day_vi(rows[-1][0])}",
        },
    ]
    if years is not None:
        conclusion = (
            f"Ai mua đúng ngày giá đóng cao nhất 2011 ({_num(peak)} USD) phải chịu lỗ sâu nhất "
            f"{_pct(loss)} và mất {_num(years, 1)} năm mới lấy lại giá mua. Mua ở vùng hưng phấn "
            "không sai về tài sản, nhưng sai về giá thì phải trả bằng thời gian rất dài."
        )
    else:
        years_wait = _num((rows[-1][0] - rows[peak_i][0]) / YEAR_SECONDS, 1)
        conclusion = (
            f"Ai mua đúng đỉnh 2011 ({_num(peak)} USD) từng lỗ sâu nhất {_pct(loss)}; tính tới "
            f"{_day_vi(rows[-1][0])} ({years_wait} năm) "
            "giá vẫn chưa về lại mức mua — dữ liệu chưa cho thấy điểm hòa vốn."
        )
    return {"title": "Mua đúng đỉnh 2011 thì sao?", "rows": rows_out, "conclusion": conclusion}


def compute_bong_bong_2011(rows: list[tuple]) -> dict:
    april = [row for row in rows if "2010-04" in _day(row[0])]
    if not april:
        raise ValueError("Không có dữ liệu tháng 4/2010.")
    start = float(april[-1][4])
    peak_i, peak = _peak_2011(rows)
    rise = (peak / start - 1) * 100
    later = [row for row in rows if row[0] >= rows[peak_i][0] + TWO_YEARS_SECONDS]
    rows_out = [
        {"label": "Giá đóng cuối tháng 4/2010", "value": _num(start) + " USD"},
        {"label": "Đỉnh 2011", "value": f"{_num(peak)} USD ngày {_day_vi(rows[peak_i][0])}"},
        {"label": "Tăng từ 4/2010 tới đỉnh", "value": _pct(rise)},
    ]
    if later:
        after2 = float(later[0][4])
        drop = (after2 / peak - 1) * 100
        rows_out.append(
            {
                "label": "Hai năm sau đỉnh",
                "value": f"{_num(after2)} USD ngày {_day_vi(later[0][0])} ({_pct(drop)})",
            }
        )
        conclusion = (
            f"Từ {_num(start)} USD cuối tháng 4/2010, giá tăng {_pct(rise)} tới đỉnh 2011 "
            f"({_num(peak)} USD). Hai năm sau đỉnh, giá chỉ còn {_num(after2)} USD ({_pct(drop)}). "
            "Bài học của Soros: nhận ra bong bóng không có nghĩa là hết tăng ngay, nhưng phải "
            "có kế hoạch rời đi trước khi đoạn giảm bắt đầu."
        )
    else:
        rows_out.append({"label": "Hai năm sau đỉnh", "value": "chưa có đủ dữ liệu"})
        conclusion = (
            f"Từ {_num(start)} USD cuối tháng 4/2010, giá tăng {_pct(rise)} tới đỉnh 2011 "
            f"({_num(peak)} USD). Dữ liệu hiện có chưa phủ đủ hai năm sau đỉnh để tính đoạn giảm."
        )
    return {"title": "Bong bóng 2011 nhìn bằng số liệu", "rows": rows_out, "conclusion": conclusion}


# ---------------------------------------------------------------------------
# 9) doi_y_2016 — Druckenmiller bán vàng đêm bầu cử
# ---------------------------------------------------------------------------


def compute_doi_y_2016(rows: list[tuple]) -> dict:
    indices = [i for i, row in enumerate(rows) if _day(row[0]) == ELECTION_2016]
    if not indices:
        raise ValueError("Không có dữ liệu ngày 08/11/2016.")
    i0 = indices[-1]
    close0 = float(rows[i0][4])
    window = [row for row in rows[i0 + 1 :] if row[0] <= rows[i0][0] + 60 * DAY]
    if not window:
        raise ValueError("Không có dữ liệu 60 ngày sau 08/11/2016.")
    low_row = min(window, key=lambda row: float(row[3]))
    low = float(low_row[3])
    drop = (low / close0 - 1) * 100
    rows_out = [
        {"label": "Giá đóng 08/11/2016", "value": _num(close0) + " USD"},
        {"label": "Đáy trong 60 ngày sau", "value": f"{_num(low)} USD ngày {_day_vi(low_row[0])}"},
        {"label": "Mức giảm", "value": _pct(drop)},
    ]
    conclusion = (
        f"Từ giá đóng {_num(close0)} USD đêm bầu cử Mỹ 08/11/2016 — đêm Druckenmiller bán hết "
        f"vàng — giá lập đáy {_num(low)} USD chỉ sau {_num((low_row[0] - rows[i0][0]) / DAY, 0)} "
        f"ngày, tức {_pct(drop)}. Khi lý do ban đầu không còn, ông đổi ý ngay; giá cũng đi "
        "theo hướng đó. Số liệu minh họa bài học đổi ý nhanh, không phải lời khuyên bán."
    )
    return {
        "title": "Đêm bầu cử Mỹ 2016: bán vàng của Druckenmiller",
        "rows": rows_out,
        "conclusion": conclusion,
    }


# ---------------------------------------------------------------------------
# 10) don_bay — đòn bẩy và những ngày biến động mạnh
# ---------------------------------------------------------------------------


def compute_don_bay(rows: list[tuple]) -> dict:
    lo = bisect_left([row[0] for row in rows], market_data.PRACTICE_START)
    rows = rows[lo:]
    if len(rows) < 30:
        raise ValueError("Không đủ dữ liệu từ 2013 để tính đòn bẩy.")
    counts = {}
    for leverage in LEVERAGES:
        threshold = 100.0 / leverage
        counts[leverage] = sum(
            1 for row in rows if (float(row[2]) - float(row[3])) / float(row[4]) * 100 >= threshold
        )
    total = len(rows)
    rows_out = [{"label": "Số ngày tính từ 2013", "value": _num(total, 0)}]
    for leverage in LEVERAGES:
        rows_out.append(
            {
                "label": (
                    f"Đủ xóa tài khoản full ký quỹ ở 1:{leverage} "
                    f"(giá đi {_num(100 / leverage, 1)}%)"
                ),
                "value": _pct(counts[leverage] / total * 100),
            }
        )
    worst = max(counts[leverage] / total * 100 for leverage in LEVERAGES)
    if worst > 0:
        conclusion = (
            f"Tính trên {total} ngày từ 2013: có {_pct(counts[100] / total * 100)} số ngày biên "
            f"độ đủ xóa sạch tài khoản full ký quỹ ở đòn bẩy 1:100, "
            f"{_pct(counts[50] / total * 100)} ở 1:50 và {_pct(counts[20] / total * 100)} ở 1:20. "
            "Đòn bẩy cao biến cả những ngày biến động bình thường thành rủi ro cháy tài khoản "
            "— như bài học anh em nhà Hunt."
        )
    else:
        conclusion = (
            f"Trên {total} ngày từ 2013, chưa ngày nào biên độ đủ xóa tài khoản full ký quỹ ở "
            "các đòn bẩy đã tính. Điều đó không có nghĩa là an toàn: biên độ một ngày chỉ là "
            "một dạng rủi ro, còn có gap cuối tuần và tin đêm."
        )
    return {
        "title": "Đòn bẩy và những ngày biến động mạnh",
        "rows": rows_out,
        "conclusion": conclusion,
    }


# ---------------------------------------------------------------------------
# 11) tuong_quan — vàng và S&P 500 theo tháng
# ---------------------------------------------------------------------------


def _pearson(xs: list[float], ys: list[float]) -> float | None:
    n = len(xs)
    if n < 2:
        return None
    mean_x, mean_y = sum(xs) / n, sum(ys) / n
    cov = sum((x - mean_x) * (y - mean_y) for x, y in zip(xs, ys))
    var_x = sum((x - mean_x) ** 2 for x in xs)
    var_y = sum((y - mean_y) ** 2 for y in ys)
    if var_x <= 0 or var_y <= 0:
        return None
    return cov / math.sqrt(var_x * var_y)


def compute_tuong_quan(rows: list[tuple]) -> dict:
    gold_month: dict[str, float] = {}
    for row in rows:
        gold_month[_day(row[0])[:7]] = float(row[4])
    sp_points = context.macro_series().get("SP500") or []
    sp_month: dict[str, float] = {}
    for date, value in sp_points:
        sp_month[str(date)[:7]] = float(value)
    months = sorted(set(gold_month) & set(sp_month))
    if len(months) < 13:
        raise ValueError("Phần dữ liệu chung của vàng và S&P 500 còn quá ít tháng.")
    gold_rets = [gold_month[m] / gold_month[months[i - 1]] - 1 for i, m in enumerate(months) if i]
    sp_rets = [sp_month[m] / sp_month[months[i - 1]] - 1 for i, m in enumerate(months) if i]
    corr = _pearson(gold_rets, sp_rets)
    worst = sorted(zip(months[1:], sp_rets, gold_rets), key=lambda item: item[1])[:5]
    sp_sum = sum(item[1] for item in worst) * 100
    gold_comp = (math.prod(1 + item[2] for item in worst) - 1) * 100
    detail = ", ".join(f"{_month_vi(item[0])}: vàng {_pct(item[2] * 100)}" for item in worst)
    rows_out = [
        {"label": "Số tháng có cả hai dữ liệu", "value": _num(len(months) - 1, 0)},
        {
            "label": "Tương quan lợi suất tháng (vàng – S&P 500)",
            "value": _num(corr, 2) if corr is not None else "không có",
        },
        {"label": "Tổng lợi suất S&P 500 trong 5 tháng giảm mạnh nhất", "value": _pct(sp_sum)},
        {"label": "Lời của vàng trong 5 tháng đó", "value": _pct(gold_comp)},
        {"label": "Chi tiết 5 tháng", "value": detail},
    ]
    if corr is not None and corr < 0:
        conclusion = (
            f"Tương quan lợi suất tháng giữa vàng và S&P 500 trên {len(months) - 1} tháng chung "
            f"là {_num(corr, 2)} (âm). Trong 5 tháng S&P 500 giảm mạnh nhất, vàng tổng "
            f"{_pct(gold_comp)}. Trên dữ liệu này, ý tưởng 'vàng thường không đi cùng nhịp với "
            "cổ phiếu' của Ray Dalio được ủng hộ."
        )
    elif corr is not None and corr > 0.5:
        conclusion = (
            f"Tương quan lợi suất tháng giữa vàng và S&P 500 là {_num(corr, 2)} — khá dương. "
            f"Trong 5 tháng S&P 500 giảm mạnh nhất, vàng {_pct(gold_comp)}. Trên giai đoạn này "
            "dữ liệu KHÔNG ủng hộ ý tưởng vàng giúp đa dạng hóa; quan hệ giữa hai tài sản thay "
            "đổi theo từng thời kỳ."
        )
    else:
        conclusion = (
            f"Tương quan lợi suất tháng giữa vàng và S&P 500 là {_num(corr, 2)} — gần trung "
            f"tính. Trong 5 tháng S&P 500 giảm mạnh nhất, vàng tổng {_pct(gold_comp)}. Quan hệ "
            "yếu như vậy có thể giúp giảm rủi ro danh mục, nhưng không đảm bảo vàng luôn chống "
            "lại cổ phiếu (như tháng 3/2020 cả hai cùng giảm)."
        )
    return {
        "title": "Vàng và cổ phiếu có đi cùng nhau?",
        "rows": rows_out,
        "conclusion": conclusion,
    }


# ---------------------------------------------------------------------------
# Bảng phép thử + cache theo mtime dữ liệu
# ---------------------------------------------------------------------------

_BUILDERS = {
    "sma200": compute_sma200,
    "dot_pha_20": compute_dot_pha_20,
    "cat_lo": compute_cat_lo,
    "chuoi_thua": compute_chuoi_thua,
    "ngay_tot_nhat": compute_ngay_tot_nhat,
    "sut_giam": compute_sut_giam,
    "mua_dinh_2011": compute_mua_dinh_2011,
    "bong_bong_2011": compute_bong_bong_2011,
    "doi_y_2016": compute_doi_y_2016,
    "don_bay": compute_don_bay,
    "tuong_quan": compute_tuong_quan,
}

_cache: dict[tuple, dict] = {}


def _macro_mtime() -> float | None:
    path = Path(get_settings().market_data_dir) / "macro.json"
    try:
        return path.stat().st_mtime
    except OSError:
        return None


def experiment_ids() -> list[str]:
    return list(_BUILDERS)


def run(key: str) -> dict:
    """Chạy một phép thử theo id trong legends.json; kết quả cache theo mtime."""
    builder = _BUILDERS.get(key)
    if builder is None:
        raise ValueError(f"Không có phép thử: {key}")
    signature = (
        market_data.data_mtime("D1"),
        market_data.data_mtime("H1"),
        _macro_mtime(),
    )
    cache_key = (key, signature)
    cached = _cache.get(cache_key)
    if cached is not None:
        return cached
    rows = _h1() if key == "cat_lo" else _d1()
    result = builder(rows)
    if len(_cache) >= 64:
        _cache.clear()
    _cache[cache_key] = result
    return result
