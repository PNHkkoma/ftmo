"""Nhập dữ liệu thật vào thư mục dữ liệu của trang (chạy theo lịch, chỉ dùng thư viện chuẩn).

python -m app.ingest --mt5-dir <.../Common/Files> --out data/market [--skip-macro]

Đọc giá MT5 tự xuất (giờ server FTMO), đổi sang UTC, bỏ nến hỏng; đọc lịch kinh tế MT5;
tải chuỗi vĩ mô từ FRED. Nguồn nào lỗi thì giữ nguyên file cũ của nguồn đó.
"""

import argparse
import csv
import json
import os
import urllib.request
from datetime import datetime, timedelta, timezone
from itertools import groupby
from pathlib import Path
from zoneinfo import ZoneInfo

NEW_YORK = ZoneInfo("America/New_York")
# Server FTMO đóng ngày lúc 17:00 New York, tức giờ server = giờ New York + 7.
BROKER_AHEAD_OF_NY = timedelta(hours=7)
PRICE_TIMEFRAMES = ("M15", "H1", "H4")
PRICE_HEADER = ["time", "open", "high", "low", "close", "volume", "spread"]
FRED_SERIES = ("DFII10", "DGS10", "DTWEXBGS", "DFEDTARU", "SP500")
FRED_URL = "https://fred.stlouisfed.org/graph/fredgraph.csv?id={}"
# Sau mốc này nến của sàn không còn bị gộp, nên không áp quy tắc để khỏi loại nhầm.
MERGED_BARS_UNTIL = datetime(2021, 2, 1)
CALENDAR_START = datetime(2010, 1, 1, tzinfo=timezone.utc)
# Số liệu Mỹ luôn ra lúc 8:30 New York; MT5 đôi khi ghi sớm một giờ.
US_0830_CODES = {
    "nonfarm-payrolls", "unemployment-rate", "average-hourly-earnings-mm",
    "consumer-price-index-mm", "consumer-price-index-yy",
    "consumer-price-index-ex-food-energy-mm", "consumer-price-index-ex-food-energy-yy",
    "producer-price-index-mm", "retail-sales-mm", "core-pce-price-index-mm",
}  # fmt: skip


def broker_wall(text: str) -> datetime:
    return datetime.strptime(
        text, "%Y.%m.%d %H:%M:%S" if text.count(":") == 2 else "%Y.%m.%d %H:%M"
    )


def broker_to_utc(wall: datetime) -> int:
    return int((wall - BROKER_AHEAD_OF_NY).replace(tzinfo=NEW_YORK).timestamp())


def read_prices(path: Path) -> list[dict]:
    rows = []
    with path.open(newline="", encoding="utf-8") as handle:
        for raw in csv.DictReader(handle):
            try:
                wall = broker_wall(raw["broker_time"])
                o, h, low, c = (float(raw[key]) for key in ("open", "high", "low", "close"))
                row = {
                    "wall": wall, "t": broker_to_utc(wall), "o": o, "h": h, "l": low, "c": c,
                    "v": int(raw["tick_volume"]),
                    "s": round(int(raw["spread_points"]) * float(raw["point"]), 2),
                }  # fmt: skip
            except (KeyError, TypeError, ValueError):
                continue
            if 0 < low <= min(o, c) and max(o, c) <= h:
                rows.append(row)
    rows.sort(key=lambda row: row["t"])
    return rows


def is_merged_bar(first: dict, rest: list[dict]) -> bool:
    """Nến đầu ngày bị gộp: biên trùng cả phần còn lại của ngày, hoặc giá không nối với nến sau."""
    if len(rest) < 3 or first["wall"].hour != 0 or first["wall"] >= MERGED_BARS_UNTIL:
        return False
    if abs(rest[0]["o"] - first["c"]) > 0.25 * (first["h"] - first["l"]):
        if rest[0]["t"] - first["t"] <= 14400 and abs(rest[0]["o"] - first["o"]) < 1.0:
            return True
    high, low = max(row["h"] for row in rest), min(row["l"] for row in rest)
    slack = max(0.5, 0.1 * (high - low))
    return (
        first["h"] >= high - slack
        and first["l"] <= low + slack
        and first["v"] >= 0.15 * sum(row["v"] for row in rest)
    )


def split_merged_bars(rows: list[dict]) -> tuple[list[dict], int]:
    """Bỏ nến đầu ngày bị sàn gộp cả ngày vào (giai đoạn 2012-2020)."""
    clean, dropped = [], 0
    for _, group in groupby(rows, key=lambda row: row["wall"].date()):
        day = list(group)
        if is_merged_bar(day[0], day[1:]):
            dropped += 1
            day = day[1:]
        clean.extend(day)
    return clean, dropped


def daily_bars(raw_h1: list[dict]) -> list[dict]:
    """Nến ngày theo ngày server. Dùng dữ liệu gốc vì nến gộp vẫn mang đúng biên cả ngày."""
    out = []
    for _, group in groupby(raw_h1, key=lambda row: row["wall"].date()):
        day = list(group)
        if len(day) < 3:
            continue
        kept, _dropped = split_merged_bars(day)
        out.append({
            "t": day[0]["t"], "o": day[0]["o"], "h": max(row["h"] for row in day),
            "l": min(row["l"] for row in day), "c": day[-1]["c"],
            "v": sum(row["v"] for row in kept), "s": day[-1]["s"],
        })  # fmt: skip
    return out


def write_text(path: Path, text: str) -> None:
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(text, encoding="utf-8", newline="\n")
    os.replace(temporary, path)


def write_prices(path: Path, rows: list[dict]) -> None:
    lines = [",".join(PRICE_HEADER)]
    lines += [f"{r['t']},{r['o']},{r['h']},{r['l']},{r['c']},{r['v']},{r['s']}" for r in rows]
    write_text(path, "\n".join(lines) + "\n")


def calendar_offset(done_path: Path) -> timedelta:
    """Độ lệch giờ server lúc xuất lịch; MT5 áp một độ lệch này cho toàn bộ lịch sử."""
    parts = (
        done_path.read_text(encoding="utf-8")
        .replace("server=", "|")
        .replace("gmt=", "|")
        .split("|")
    )
    minutes = round(
        (broker_wall(parts[1].strip()) - broker_wall(parts[2].strip())).total_seconds() / 60
    )
    return timedelta(minutes=round(minutes / 30) * 30)


def read_calendar(path: Path, offset: timedelta) -> list[dict]:
    number = lambda text: float(text) if text else None  # noqa: E731
    events = []
    with path.open(newline="", encoding="utf-8") as handle:
        for raw in csv.DictReader(handle, delimiter="\t", quoting=csv.QUOTE_NONE):
            if raw["time_mode"] != "0":
                continue
            moment = (broker_wall(raw["server_time"]) - offset).replace(tzinfo=timezone.utc)
            if moment < CALENDAR_START:
                continue
            if raw["country"] == "US" and raw["code"] in US_0830_CODES:
                if moment.astimezone(NEW_YORK).strftime("%H:%M") == "07:30":
                    moment += timedelta(hours=1)
            events.append({
                "t": int(moment.timestamp()), "country": raw["country"], "code": raw["code"],
                "name": raw["name"], "impact": int(raw["importance"]), "unit": int(raw["unit"]),
                "mult": int(raw["multiplier"]), "digits": int(raw["digits"]),
                "actual": number(raw["actual"]), "forecast": number(raw["forecast"]),
                "previous": number(raw["previous"]), "revised": number(raw["revised"]),
            })  # fmt: skip
    events.sort(key=lambda event: (event["t"], -event["impact"]))
    return events


def fetch_macro() -> dict[str, list]:
    series = {}
    for name in FRED_SERIES:
        with urllib.request.urlopen(FRED_URL.format(name), timeout=60) as response:
            text = response.read().decode("utf-8")
        points = [line.split(",") for line in text.splitlines()[1:]]
        series[name] = [[day, float(value)] for day, value in points if value not in ("", ".")]
        if len(series[name]) < 500:
            raise ValueError(f"FRED {name} trả về quá ít dữ liệu")
    return series


def run(mt5_dir: Path, out: Path, with_macro: bool) -> dict:
    out.mkdir(parents=True, exist_ok=True)
    meta_path = out / "meta.json"
    meta = json.loads(meta_path.read_text(encoding="utf-8")) if meta_path.is_file() else {}
    errors = []
    dropped = {}
    for timeframe in PRICE_TIMEFRAMES:
        try:
            raw = read_prices(mt5_dir / "ftmo_history" / f"XAUUSD_{timeframe}.csv")
            if len(raw) < 500:
                raise ValueError("quá ít nến")
            rows, dropped[timeframe] = split_merged_bars(raw)
            write_prices(out / f"XAUUSD_{timeframe}.csv", rows)
            if timeframe == "H1":
                write_prices(out / "XAUUSD_D1.csv", daily_bars(raw))
                meta["price_to"] = rows[-1]["t"] + 3600
        except (OSError, ValueError) as error:
            errors.append(f"{timeframe}: {error}")
    if dropped:
        meta["merged_bars_removed"] = dropped
    try:
        offset = calendar_offset(mt5_dir / "ga_calendar.done")
        events = read_calendar(mt5_dir / "ga_calendar.tsv", offset)
        if len(events) < 1000:
            raise ValueError("quá ít sự kiện")
        write_text(
            out / "calendar.json", json.dumps(events, ensure_ascii=False, separators=(",", ":"))
        )
        meta["calendar_events"] = len(events)
        meta["calendar_actual_to"] = max(e["t"] for e in events if e["actual"] is not None)
    except (OSError, ValueError, IndexError) as error:
        errors.append(f"lịch kinh tế: {error}")
    if with_macro:
        try:
            macro = fetch_macro()
            write_text(out / "macro.json", json.dumps(macro, separators=(",", ":")))
            meta["macro_to"] = macro["DFII10"][-1][0]
        except (OSError, ValueError) as error:
            errors.append(f"FRED: {error}")
    meta["updated_at"] = int(datetime.now(timezone.utc).timestamp())
    meta["errors"] = errors
    write_text(meta_path, json.dumps(meta, ensure_ascii=False, indent=1))
    return meta


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mt5-dir", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--skip-macro", action="store_true")
    args = parser.parse_args()
    meta = run(args.mt5_dir, args.out, with_macro=not args.skip_macro)
    print(json.dumps(meta, ensure_ascii=False))
    return 1 if meta["errors"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
