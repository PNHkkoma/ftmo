"""Tình huống luyện tập trên dữ liệu thật: đọc app/data/scenarios.json, cắt nến thật.

Không còn giá mô phỏng: mỗi tình huống chỉ là một khoảng thời gian thật [from, to]
trên một khung. Thiếu dữ liệu giá thì báo DataUnavailable (API trả 503).
Dòng sự kiện sinh từ lịch kinh tế và kho tin đã kiểm nguồn (app/data/events.json).
"""

import bisect
import json
import threading
from datetime import datetime, timezone
from pathlib import Path

from app.services import context, market_data

SCENARIOS_PATH = Path(__file__).resolve().parent.parent / "data" / "scenarios.json"

START_BALANCE = 10000.0
# Giới hạn số sự kiện trong một tình huống để dòng sự kiện không quá dày.
MAX_EVENTS = 12
# Nếu tổng sự kiện còn ít hơn MAX_EVENTS thì bổ sung lịch impact 2.
FALLBACK_IMPACT = 2

_specs_cache: dict[tuple[str, float], list[dict]] = {}
_cache_lock = threading.Lock()


def _parse_iso(text: str) -> int | None:
    try:
        moment = datetime.fromisoformat(str(text).replace("Z", "+00:00"))
    except ValueError:
        return None
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=timezone.utc)
    return int(moment.timestamp())


def _iso(ts: int | None) -> str | None:
    if ts is None:
        return None
    return datetime.fromtimestamp(int(ts), tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _specs() -> list[dict]:
    """Danh sách tình huống từ scenarios.json, cache theo mtime."""
    try:
        mtime = SCENARIOS_PATH.stat().st_mtime
    except OSError:
        return []
    key = (str(SCENARIOS_PATH), mtime)
    with _cache_lock:
        cached = _specs_cache.get(key)
    if cached is not None:
        return cached
    try:
        data = json.loads(SCENARIOS_PATH.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        data = []
    specs = data if isinstance(data, list) else []
    with _cache_lock:
        if len(_specs_cache) >= 8:
            _specs_cache.clear()
        _specs_cache[key] = specs
    return specs


def _spec_by_id(scenario_id: str) -> dict | None:
    return next((spec for spec in _specs() if spec.get("id") == scenario_id), None)


def list_scenarios() -> list[dict]:
    """Danh sách tóm tắt cho GET /api/scenarios."""
    return [
        {
            "id": spec["id"],
            "title": spec.get("title", spec["id"]),
            "level": spec.get("level", "trung_binh"),
            "summary": spec.get("summary", ""),
        }
        for spec in _specs()
        if spec.get("id")
    ]


def _calendar_text(event: dict) -> str:
    """Câu mô tả sự kiện lịch, không suy diễn quan hệ tin–giá, không dùng số dự báo.

    Số "dự báo" trong lịch MT5 là ước tính của MetaQuotes nên không bao giờ hiện:
    câu văn chỉ dùng thực tế và kỳ trước (revised nếu có, không thì previous).
    """
    title = context.event_title(event)
    actual = context.format_event_value(event, "actual")
    previous = context.format_previous(event)
    # Phát biểu/điều trần/họp báo không có số liệu: kể bằng đúng hành động.
    is_person_event = str(event.get("code") or "").endswith(
        ("-speech", "-testimony", "-press-conference")
    )
    if actual is not None:
        text = f"{title}: thực tế {actual}"
        if previous is not None:
            text += f", kỳ trước {previous}"
        return text + "."
    if previous is not None and not is_person_event:
        return f"{title} sắp công bố, kỳ trước {previous}."
    if is_person_event:
        if title.startswith("Phát biểu của "):
            return f"{title[len('Phát biểu của ') :]} phát biểu."
        if title.startswith("Điều trần trước Quốc hội của "):
            return f"{title[len('Điều trần trước Quốc hội của ') :]} điều trần trước Quốc hội."
    return f"{title} diễn ra."


def _bar_of(ts: int, bar_times: list[int], tf_seconds: int) -> int:
    """Chỉ số nến chứa mốc ts (nến mở trước hoặc đúng ts); kẹp vào phạm vi."""
    index = bisect.bisect_right(bar_times, ts) - 1
    return max(0, min(index, len(bar_times) - 1))


def _bar_after(ts: int, bar_times: list[int]) -> int:
    """Chỉ số nến đầu tiên có giờ mở ≥ ts; kẹp vào phạm vi."""
    index = bisect.bisect_left(bar_times, ts)
    return max(0, min(index, len(bar_times) - 1))


def _merge_same_hour(events: list[dict]) -> list[tuple]:
    """Gộp các tin ra cùng giờ thành MỘT mục: tin quan trọng nhất trước.

    Mục chính là tin đại diện theo pick_key_event; tối đa 2 tin phụ được liệt kê
    ở phần "cùng lúc", tin thứ ba trở đi cùng giờ thì bỏ. Trả về bộ
    (t, text, kind, url, key) với key là tin đại diện để giao diện lấy trường
    có cấu trúc (title, actual, previous, gold_move, country_name, impact).
    """
    groups: dict[int, list[dict]] = {}
    for event in events:
        groups.setdefault(int(event["t"]) // 3600, []).append(event)
    merged: list[tuple] = []
    for bucket in sorted(groups):
        group = groups[bucket]
        key = context.pick_key_event(group)
        rest = [event for event in group if event is not key]
        subs: list[dict] = []
        while rest and len(subs) < 2:
            sub = context.pick_key_event(rest)
            rest.remove(sub)
            subs.append(sub)
        main_text = _calendar_text(key)
        if subs:
            joined = "; ".join(_calendar_text(sub).rstrip(".") for sub in subs)
            main_text = f"{main_text} (cùng lúc: {joined})."
        merged.append((int(key["t"]), main_text, "calendar", None, key))
    return merged


def _calendar_events(spec: dict, t_from: int, t_to: int, total: int) -> list[dict]:
    """Sự kiện lịch impact 3 trong khoảng, gộp theo giờ; bổ sung impact 2 nếu còn ít."""
    main = [event for event in context.calendar_between(t_from, t_to) if event.get("impact") == 3]
    out = _merge_same_hour(main)
    if total + len(out) < MAX_EVENTS:
        fallback = [
            event
            for event in context.calendar_between(t_from, t_to)
            if event.get("impact") == FALLBACK_IMPACT
        ]
        seen_hours = {int(event["t"]) // 3600 for event in main}
        out.extend(_merge_same_hour([e for e in fallback if int(e["t"]) // 3600 not in seen_hours]))
    return out


def build_events(spec: dict, t_from: int, t_to: int, bar_times: list[int]) -> list[dict]:
    """Dòng sự kiện: lịch kinh tế + tin đã kiểm nguồn, đặt vào nến tương ứng.

    Tin events.json đặt ở nến đầu tiên có t >= `reveal` (lúc tin ra công chúng),
    text là câu `flash` — không dùng title vì title có thể kể cả diễn biến giá về
    sau. Tình huống kết thúc trước `reveal` thì không có mục tin đó.
    Mục lịch kèm trường có cấu trúc (title, actual, previous, gold_move,
    country_name, impact) lấy từ tin đại diện để giao diện không phải tách text.
    """
    timeframe = spec["timeframe"]
    tf_seconds = market_data.TF_SECONDS[timeframe]
    total = 0
    events: list[dict] = []
    for item in context.news_between(t_from, t_to):
        reveal = context.iso_to_epoch(str(item.get("reveal") or item.get("from") or ""))
        if reveal is None or reveal > t_to:
            continue
        url = (item.get("sources") or [None])[0]
        events.append(
            {
                "bar": _bar_after(reveal, bar_times),
                "t": reveal,
                "text": str(item.get("flash") or "Sự kiện lớn đã kiểm nguồn."),
                "kind": "news",
                "id": item.get("id"),
                "url": url,
            }
        )
        total += 1
    for t, text, kind, url, key in _calendar_events(spec, t_from, t_to, total):
        entry = {
            "bar": _bar_of(t, bar_times, tf_seconds),
            "t": t,
            "text": text,
            "kind": kind,
            "url": url,
        }
        if key is not None:
            formatted = context.calendar_item(key, timeframe)
            entry.update(
                {
                    "title": formatted["title"],
                    "actual": formatted["actual"],
                    "previous": formatted["previous"],
                    "gold_move": formatted["gold_move"],
                    "country_name": formatted["country_name"],
                    "impact": formatted["impact"],
                }
            )
        events.append(entry)
    events.sort(key=lambda item: (item["bar"], item["t"]))
    return events


def _to_candle(row: tuple) -> dict:
    ts, o, h, low, c, v, spread = row
    return {
        "t": int(ts),
        "o": float(o),
        "h": float(h),
        "l": float(low),
        "c": float(c),
        "v": float(v),
        "s": round(max(float(spread), market_data.MIN_SPREAD), 2),
    }


def get_scenario(scenario_id: str) -> dict | None:
    """Chi tiết tình huống: nến thật cắt theo [from, to]; None nếu không có id."""
    spec = _spec_by_id(scenario_id)
    if spec is None:
        return None
    timeframe = spec.get("timeframe")
    if timeframe not in market_data.TF_SECONDS:
        raise ValueError(f"Tình huống {scenario_id} có khung không hợp lệ: {timeframe}")
    t_from = _parse_iso(str(spec.get("from") or ""))
    t_to = _parse_iso(str(spec.get("to") or ""))
    if t_from is None or t_to is None or t_to <= t_from:
        raise ValueError(f"Tình huống {scenario_id} có khoảng thời gian không hợp lệ.")
    rows = market_data.rows_between(timeframe, t_from, t_to)
    if not rows:
        raise market_data.DataUnavailable(
            f"Chưa có dữ liệu giá XAU/USD ({timeframe}) cho khoảng thời gian của tình huống này."
        )
    candles = [_to_candle(row) for row in rows]
    bar_times = [bar["t"] for bar in candles]
    start = int(spec.get("start") or 1)
    reveal_from = max(1, min(start, len(candles) - 1))
    return {
        "id": spec["id"],
        "title": spec.get("title", spec["id"]),
        "level": spec.get("level", "trung_binh"),
        "context": spec.get("context", ""),
        "objective": spec.get("objective", ""),
        "timeframe": timeframe,
        "reveal_from": reveal_from,
        "bars": candles,
        "spread": [bar["s"] for bar in candles],
        "slippage": [0.0] * len(candles),
        "events": build_events(spec, t_from, t_to, bar_times),
        "debrief": list(spec.get("debrief") or []),
        "start_balance": START_BALANCE,
        "period": {"from": _iso(candles[0]["t"]), "to": _iso(candles[-1]["t"])},
    }
