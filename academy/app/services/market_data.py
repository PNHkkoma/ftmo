import csv
import random
import threading
from datetime import datetime, timezone
from pathlib import Path

from app.config import get_settings
from app.services import market_sim

TIMEFRAMES = ("M15", "H1", "H4", "D1")

_cache: dict[tuple[str, float], list[tuple] | None] = {}
_cache_lock = threading.Lock()
_CACHE_MAX_ENTRIES = 16
_MISS = object()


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
                except (KeyError, TypeError, ValueError):
                    continue
                if high < max(open_px, close_px) or low > min(open_px, close_px):
                    continue
                rows.append((ts, open_px, high, low, close_px, volume))
    except (OSError, UnicodeDecodeError):
        return None
    if not rows:
        return None
    rows.sort(key=lambda item: item[0])
    return rows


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


def _csv_path(timeframe: str) -> Path:
    data_dir = Path(get_settings().market_data_dir)
    return data_dir / f"XAUUSD_{timeframe}.csv"


def real_rows(timeframe: str) -> list[tuple] | None:
    if timeframe not in TIMEFRAMES:
        return None
    return _cached_rows(_csv_path(timeframe))


def _to_dicts(rows: list[tuple]) -> list[dict]:
    return [
        {"t": ts, "o": o, "h": h, "l": low, "c": c, "v": v}
        for ts, o, h, low, c, v in rows
    ]


def _period_of(bars: list[dict]) -> dict:
    if not bars:
        return {"from": None, "to": None}
    return {"from": iso_from_ts(bars[0]["t"]), "to": iso_from_ts(bars[-1]["t"])}


def _select_segment(rows: list[tuple], bars: int, seed: int, window: str) -> list[tuple]:
    total = len(rows)
    count = max(1, int(bars))
    if total <= count:
        return list(rows)
    if window == "random":
        start = random.Random(seed).randint(0, total - count)
    else:
        start = total - count
    return list(rows[start : start + count])


def load_history(
    timeframe: str, bars: int, seed: int, regime: str = "auto"
) -> tuple[list[dict], str, bool]:
    candles = market_sim.simulate_candles(seed, timeframe, bars, regime)
    return candles, "market_sim", True


def load_history_with_source(
    timeframe: str,
    bars: int,
    seed: int,
    regime: str = "auto",
    source: str = "sim",
    window: str = "latest",
) -> dict:
    if timeframe not in TIMEFRAMES:
        raise ValueError(f"Khung thời gian không hỗ trợ: {timeframe}")
    if source == "real":
        rows = real_rows(timeframe)
        if rows:
            segment = _select_segment(rows, bars, seed, window)
            bars_out = _to_dicts(segment)
            return {
                "bars": bars_out,
                "source": f"market_data:XAUUSD_{timeframe}.csv",
                "simulated": False,
                "notice": None,
                "period": _period_of(bars_out),
            }
        candles = market_sim.simulate_candles(seed, timeframe, bars, regime)
        return {
            "bars": candles,
            "source": "market_sim",
            "simulated": True,
            "notice": (
                f"Máy chủ chưa có dữ liệu giá thật XAU/USD cho khung {timeframe}; "
                "đang dùng dữ liệu mô phỏng."
            ),
            "period": _period_of(candles),
        }
    candles = market_sim.simulate_candles(seed, timeframe, bars, regime)
    return {
        "bars": candles,
        "source": "market_sim",
        "simulated": True,
        "notice": None,
        "period": _period_of(candles),
    }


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
