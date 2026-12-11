import csv
from datetime import datetime, timezone
from pathlib import Path

from app.config import get_settings
from app.services import market_sim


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


def _read_csv(path: Path, limit: int) -> list[dict] | None:
    rows: list[dict] = []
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
                rows.append(
                    {
                        "t": ts,
                        "o": open_px,
                        "h": high,
                        "l": low,
                        "c": close_px,
                        "v": volume,
                    }
                )
    except OSError:
        return None
    if not rows:
        return None
    rows.sort(key=lambda item: item["t"])
    return rows[-limit:]


def load_history(
    timeframe: str, bars: int, seed: int, regime: str = "auto"
) -> tuple[list[dict], str, bool]:
    data_dir = Path(get_settings().market_data_dir)
    csv_path = data_dir / f"XAUUSD_{timeframe}.csv"
    if csv_path.is_file():
        rows = _read_csv(csv_path, bars)
        if rows:
            return rows, f"market_data:{csv_path.name}", False
    candles = market_sim.simulate_candles(seed, timeframe, bars, regime)
    return candles, "market_sim", True
