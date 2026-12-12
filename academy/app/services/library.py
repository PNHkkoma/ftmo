"""Kho sự kiện (/api/events) và kho huyền thoại (/api/legends).

/api/events: toàn bộ app/data/events.json kèm biến động giá thật tính từ nến H1.
/api/legends: legends.json kèm kết quả phép thử đã tính; lỗi một phép thử không
làm hỏng cả trang (kết quả tương ứng trả null).
"""

import json
from bisect import bisect_right
from pathlib import Path

from app.services import context, experiments, market_data

LEGENDS_PATH = Path(__file__).resolve().parent.parent / "data" / "legends.json"
H1 = "H1"


def event_move(item: dict) -> dict | None:
    """Biến động giá thật quanh sự kiện, tính từ nến H1 phủ [from, to].

    before = giá mở nến chứa mốc `from`; nếu `from` rơi vào nghỉ giờ (nghỉ đêm,
    cuối tuần) thì lấy nến đầu tiên mở sau mốc đó. after = giá đóng nến chứa
    mốc `to`; high/low = cực trị trong các nến đó; *_pct tính theo before.
    Thiếu dữ liệu (sự kiện ở tương lai hoặc ngoài vùng giá đã tải) trả None,
    không sinh số thay thế.
    """
    t0 = context.iso_to_epoch(str(item.get("from") or ""))
    t1 = context.iso_to_epoch(str(item.get("to") or ""))
    if t0 is None or t1 is None or t1 < t0:
        return None
    rows = market_data.real_rows(H1)
    if not rows:
        return None
    i0 = market_data.index_at(H1, t0)
    if i0 is None or not rows[i0][0] <= t0 < rows[i0][0] + market_data.TF_SECONDS[H1]:
        # Mốc from nằm trong gap: lấy nến đầu tiên có giờ mở sau mốc.
        i0 = bisect_right([row[0] for row in rows], t0)
        if i0 >= len(rows):
            return None
    i1 = market_data.index_at(H1, t1)
    if i1 is None or i1 < i0:
        return None
    window = rows[i0 : i1 + 1]
    before = float(window[0][1])
    after = float(window[-1][4])
    high = max(float(row[2]) for row in window)
    low = min(float(row[3]) for row in window)
    return {
        "before": round(before, 2),
        "after": round(after, 2),
        "high": round(high, 2),
        "low": round(low, 2),
        "change_pct": round((after / before - 1) * 100, 2),
        "high_pct": round((high / before - 1) * 100, 2),
        "low_pct": round((low / before - 1) * 100, 2),
    }


def list_events() -> list[dict]:
    """Toàn bộ sự kiện lớn đã kiểm nguồn + biến động giá thật của từng sự kiện."""
    return [{**item, "move": event_move(item)} for item in context.news_items()]


def _load_legends() -> list[dict]:
    try:
        data = json.loads(LEGENDS_PATH.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    return data if isinstance(data, list) else []


def list_legends() -> list[dict]:
    """Huyền thoại + kết quả phép thử; một phép thử lỗi chỉ để null ở dòng đó."""
    out = []
    for legend in _load_legends():
        item = dict(legend)
        result = None
        key = legend.get("experiment")
        if key:
            try:
                result = experiments.run(str(key))
            except Exception:  # noqa: BLE001 - lỗi một phép thử không được hỏng cả trang
                result = None
        item["experiment_result"] = result
        out.append(item)
    return out
