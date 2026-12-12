"""Dữ liệu giá thật XAU/USD đọc từ các file do app.ingest ghi ra MARKET_DATA_DIR.

Nguyên tắc V2: không sinh giá thay thế ở bất kỳ đâu. Thiếu dữ liệu thì báo
DataUnavailable để API trả 503 với thông báo tiếng Việt.
"""

import bisect
import csv
import json
import random
import threading
from datetime import datetime, timezone
from pathlib import Path

from app.config import get_settings

TIMEFRAMES = ("M15", "H1", "H4", "D1")
TF_SECONDS = {"M15": 900, "H1": 3600, "H4": 14400, "D1": 86400}
# Luyện tập chỉ lấy dữ liệu từ 2013-01-01 vì trước đó giờ nến lệch với lịch kinh tế.
PRACTICE_START = 1356998400
# Spread trả ra API luôn tối thiểu 0.20 USD (hợp đồng THIET-KE-V2.md).
MIN_SPREAD = 0.20

_cache: dict[tuple[str, float], list[tuple] | None] = {}
_cache_lock = threading.Lock()
_CACHE_MAX_ENTRIES = 16
_MISS = object()


class DataUnavailable(Exception):
    """Không có dữ liệu thật cho yêu cầu hiện tại."""


def iso_from_ts(ts: int | None) -> str | None:
    if ts is None:
        return None
    return datetime.fromtimestamp(int(ts), tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _parse_time(raw: object) -> int | None:
    text = str(raw or "").strip()
    if not text:
        return None
    if text.lstrip("-").isdigit():
        return int(text)
    try:
        moment = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        return None
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=timezone.utc)
    return int(moment.timestamp())


def _parse_csv(path: Path) -> list[tuple] | None:
    """Đọc CSV nến: time,open,high,low,close,volume,spread (spread có thể thiếu, mặc định 0)."""
    rows: list[tuple] = []
    try:
        with path.open(newline="", encoding="utf-8") as handle:
            for row in csv.DictReader(handle):
                ts = _parse_time(row.get("time"))
                if ts is None:
                    continue
                try:
                    open_px = float(row["open"])
                    high = float(row["high"])
                    low = float(row["low"])
                    close_px = float(row["close"])
                    volume = float(row.get("volume") or 0.0)
                    spread = float(row.get("spread") or 0.0)
                except (KeyError, TypeError, ValueError):
                    continue
                if high < max(open_px, close_px) or low > min(open_px, close_px):
                    continue
                rows.append((ts, open_px, high, low, close_px, volume, spread))
    except (OSError, UnicodeDecodeError):
        return None
    if not rows:
        return None
    rows.sort(key=lambda item: item[0])
    return rows


def _row_time(row: tuple) -> int:
    return row[0]


def _cached_rows(path: Path) -> list[tuple] | None:
    try:
        mtime = path.stat().st_mtime
    except OSError:
        return None
    key = (str(path), mtime)
    with _cache_lock:
        cached = _cache.get(key, _MISS)
        if cached is not _MISS:
            return cached
        if len(_cache) >= _CACHE_MAX_ENTRIES:
            _cache.clear()
    rows = _parse_csv(path)
    with _cache_lock:
        _cache[key] = rows
    return rows


def clear_cache() -> None:
    with _cache_lock:
        _cache.clear()
        _meta_cache.clear()


def csv_path(timeframe: str) -> Path:
    data_dir = Path(get_settings().market_data_dir)
    return data_dir / f"XAUUSD_{timeframe}.csv"


def data_mtime(timeframe: str) -> float | None:
    """Thời điểm sửa file CSV của khung; None nếu chưa có file."""
    try:
        return csv_path(timeframe).stat().st_mtime
    except OSError:
        return None


def real_rows(timeframe: str) -> list[tuple] | None:
    """Nến thật dạng tuple (t, o, h, l, c, v, spread); None nếu chưa có dữ liệu."""
    if timeframe not in TIMEFRAMES:
        return None
    return _cached_rows(csv_path(timeframe))


def rows_between(timeframe: str, t0: int, t1: int) -> list[tuple]:
    """Nến thật có giờ mở nến trong khoảng [t0, t1] (gồm cả hai đầu)."""
    rows = real_rows(timeframe)
    if not rows:
        raise DataUnavailable(f"Chưa có dữ liệu giá XAU/USD cho khung {timeframe}.")
    lo = bisect.bisect_left(rows, t0, key=_row_time)
    hi = bisect.bisect_right(rows, t1, key=_row_time)
    return rows[lo:hi]


def index_at(timeframe: str, t: int) -> int | None:
    """Chỉ số nến cuối cùng có giờ mở nến <= t (tìm bằng bisect); None nếu t trước dữ liệu."""
    rows = real_rows(timeframe)
    if not rows:
        raise DataUnavailable(f"Chưa có dữ liệu giá XAU/USD cho khung {timeframe}.")
    index = bisect.bisect_right(rows, t, key=_row_time) - 1
    return index if index >= 0 else None


def _year_range(year: int) -> tuple[int, int]:
    try:
        start = int(datetime(year, 1, 1, tzinfo=timezone.utc).timestamp())
        end = int(datetime(year + 1, 1, 1, tzinfo=timezone.utc).timestamp())
    except ValueError as error:
        raise ValueError(f"Năm không hợp lệ: {year}") from error
    return start, end


def practice_pool(timeframe: str, year: int | None = None) -> list[tuple]:
    """Nến thật dành cho luyện tập: từ PRACTICE_START, hoặc thu hẹp trong một năm."""
    rows = real_rows(timeframe)
    if not rows:
        raise DataUnavailable(f"Chưa có dữ liệu giá XAU/USD cho khung {timeframe}.")
    lo = bisect.bisect_left(rows, PRACTICE_START, key=_row_time)
    pool = rows[lo:]
    if year is not None:
        start, end = _year_range(year)
        a = bisect.bisect_left(pool, start, key=_row_time)
        b = bisect.bisect_left(pool, end, key=_row_time)
        pool = pool[a:b]
    if not pool:
        if year is not None:
            raise DataUnavailable(f"Chưa có dữ liệu giá XAU/USD trong năm {year}.")
        raise DataUnavailable("Chưa có dữ liệu giá XAU/USD cho khoảng thời gian yêu cầu.")
    return list(pool)


def practice_segment(
    timeframe: str, bars: int, seed: int = 0, year: int | None = None
) -> list[tuple]:
    """Đoạn nến luyện tập chọn ngẫu nhiên (tất định theo seed) trong vùng luyện tập."""
    pool = practice_pool(timeframe, year)
    count = max(1, int(bars))
    if len(pool) <= count:
        return pool
    start = random.Random(seed).randint(0, len(pool) - count)
    return pool[start : start + count]


def _to_dicts(rows: list[tuple]) -> list[dict]:
    return [
        {
            "t": ts,
            "o": o,
            "h": h,
            "l": low,
            "c": c,
            "v": v,
            "s": round(max(spread, MIN_SPREAD), 2),
        }
        for ts, o, h, low, c, v, spread in rows
    ]


def _period_of(bars: list[dict]) -> dict:
    if not bars:
        return {"from": None, "to": None}
    return {"from": iso_from_ts(bars[0]["t"]), "to": iso_from_ts(bars[-1]["t"])}


def history(
    timeframe: str, bars: int, seed: int = 0, window: str = "latest", year: int | None = None
) -> dict:
    """Nến thật cho luyện tập: 100% dữ liệu thật, thiếu dữ liệu thì DataUnavailable."""
    if timeframe not in TIMEFRAMES:
        raise ValueError(f"Khung thời gian không hỗ trợ: {timeframe}")
    if window == "random":
        segment = practice_segment(timeframe, bars, seed, year)
    else:
        pool = practice_pool(timeframe, year)
        segment = pool[-max(1, int(bars)) :]
    bars_out = _to_dicts(segment)
    return {"period": _period_of(bars_out), "bars": bars_out}


def real_sources() -> dict:
    available: dict[str, bool] = {}
    ranges: dict[str, dict] = {}
    for timeframe in TIMEFRAMES:
        rows = real_rows(timeframe)
        available[timeframe] = bool(rows)
        if rows:
            ranges[timeframe] = {
                "from": iso_from_ts(rows[0][0]),
                "to": iso_from_ts(rows[-1][0]),
                "bars": len(rows),
            }
    return {"real_available": available, "ranges": ranges}


_meta_cache: dict[tuple[str, float], dict] = {}


def load_meta() -> dict:
    """Nội dung meta.json do app.ingest ghi; trả {} nếu chưa có file."""
    path = Path(get_settings().market_data_dir) / "meta.json"
    try:
        mtime = path.stat().st_mtime
    except OSError:
        return {}
    key = (str(path), mtime)
    with _cache_lock:
        cached = _meta_cache.get(key)
    if cached is not None:
        return cached
    try:
        meta = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    if not isinstance(meta, dict):
        meta = {}
    with _cache_lock:
        _meta_cache[key] = meta
    return meta


def status() -> dict:
    """Nội dung meta + khoảng dữ liệu của từng khung, cho nhãn "Giá thật XAU/USD"."""
    return {"meta": load_meta(), "ranges": real_sources()["ranges"]}
