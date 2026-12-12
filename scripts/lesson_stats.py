"""Tính lại các con số thống kê được dẫn trong bài học từ giá thật (tiêu chí J4).

python scripts/lesson_stats.py            (đọc data/market)
Phương pháp nằm ngay trong từng hàm. Dữ liệu từ 2013, đã bỏ nến hỏng.
"""

import json
import statistics as st
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data" / "market"
START = datetime(2013, 1, 1, tzinfo=timezone.utc).timestamp()


def load(timeframe):
    lines = (DATA / f"XAUUSD_{timeframe}.csv").read_text(encoding="utf-8").splitlines()[1:]
    rows = [line.split(",") for line in lines]
    bars = [(int(r[0]), float(r[1]), float(r[2]), float(r[3]), float(r[4])) for r in rows]
    return [bar for bar in bars if bar[0] >= START]


def atr(bars, period=14):
    out, value = [None] * len(bars), None
    ranges = [bars[0][2] - bars[0][3]]
    for prev, bar in zip(bars, bars[1:]):
        ranges.append(max(bar[2], prev[4]) - min(bar[3], prev[4]))
    for i, true_range in enumerate(ranges):
        if i == period - 1:
            value = sum(ranges[:period]) / period
        elif i >= period:
            value = (value * (period - 1) + true_range) / period
        out[i] = value
    return out


def bollinger_inside(bars):
    """Tỷ lệ nến đóng cửa nằm trong dải SMA20 ± 2 độ lệch chuẩn (tổng thể)."""
    closes = [bar[4] for bar in bars]
    inside = total = 0
    for i in range(19, len(closes)):
        window = closes[i - 19 : i + 1]
        mean, dev = sum(window) / 20, st.pstdev(window)
        inside += mean - 2 * dev <= closes[i] <= mean + 2 * dev
        total += 1
    return inside / total


def retracements(bars, k=5):
    """Độ sâu nhịp hồi so với sóng trước nó.

    Đỉnh/đáy xoay: cao nhất/thấp nhất trong k nến mỗi bên, gộp đỉnh/đáy liên tiếp cùng loại
    (giữ điểm cực trị hơn). Chỉ lấy sóng dài hơn 3 ATR14 và nhịp hồi chưa xóa hết sóng (<100%).
    """
    averages = atr(bars)
    points = []
    for i in range(k, len(bars) - k):
        window = bars[i - k : i + k + 1]
        if bars[i][2] == max(bar[2] for bar in window):
            points.append((i, "H", bars[i][2]))
        if bars[i][3] == min(bar[3] for bar in window):
            points.append((i, "L", bars[i][3]))
    zigzag = []
    for point in points:
        if zigzag and zigzag[-1][1] == point[1]:
            better = point[2] > zigzag[-1][2] if point[1] == "H" else point[2] < zigzag[-1][2]
            if better:
                zigzag[-1] = point
        else:
            zigzag.append(point)
    depths = []
    for a, b, c in zip(zigzag, zigzag[1:], zigzag[2:]):
        leg = abs(b[2] - a[2])
        if averages[b[0]] and leg > 3 * averages[b[0]]:
            depths.append(abs(c[2] - b[2]) / leg)
    return [depth for depth in depths if depth < 1]


def news_candles(code):
    """Biên nến M15 chứa tin (% giá) và tỷ lệ 3 nến sau đi ngược hướng nến đó."""
    bars = load("M15")
    index = {bar[0]: i for i, bar in enumerate(bars)}
    events = json.loads((DATA / "calendar.json").read_text(encoding="utf-8"))
    sizes, reversed_count = [], 0
    for event in events:
        i = index.get(event["t"] // 900 * 900)
        if event["code"] != code or event["country"] != "US" or event["actual"] is None or i is None:
            continue
        if i + 3 >= len(bars):
            continue
        bar = bars[i]
        sizes.append((bar[2] - bar[3]) / bar[4] * 100)
        reversed_count += (bar[4] - bar[1]) * (bars[i + 3][4] - bar[4]) < 0
    sizes.sort()
    return len(sizes), st.median(sizes), sizes[int(0.9 * (len(sizes) - 1))], reversed_count / len(sizes)


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    recent = datetime(2026, 11, 1, tzinfo=timezone.utc).timestamp()
    for timeframe in ("M15", "H1", "H4", "D1"):
        bars = load(timeframe)
        averages = atr(bars)
        pairs = [(bar, value) for bar, value in zip(bars, averages) if value]
        percent = st.median(value / bar[4] * 100 for bar, value in pairs)
        now = st.median(value for bar, value in pairs if bar[0] >= recent)
        print(f"{timeframe}: trong Bollinger {bollinger_inside(bars):.1%}; ATR14 {percent:.2f}% giá, "
              f"từ 11/2026 trung vị {now:.1f} USD")  # fmt: skip
    for timeframe in ("H4", "D1"):
        depths = retracements(load(timeframe))
        share = {f"{i * 10}%": round(sum(i / 10 <= d < (i + 1) / 10 for d in depths) / len(depths) * 100)
                 for i in range(1, 10)}  # fmt: skip
        print(f"{timeframe}: {len(depths)} nhịp hồi, phân bố độ sâu (% số nhịp): {share}")
    for label, code in (("NFP", "nonfarm-payrolls"), ("CPI", "consumer-price-index-mm"),
                        ("Fed", "fed-interest-rate-decision")):  # fmt: skip
        count, median, top, back = news_candles(code)
        print(f"{label}: {count} lần, biên nến 15 phút trung vị {median:.2f}%, 10% lớn nhất từ {top:.2f}%, "
              f"45 phút sau đi ngược {back:.0%}")  # fmt: skip


if __name__ == "__main__":
    main()
