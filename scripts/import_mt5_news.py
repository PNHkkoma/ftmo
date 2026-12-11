"""Copy a validated native MT5 calendar export to the API's local calendar.

Unconfirmed, stale, partial, empty or malformed exports leave the previous
calendar untouched; its original freshness timestamp is never extended.
"""

import csv
import io
import json
import os
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from app.domain.news_calendar import aware_timestamp, event_interval


def sync_news(source: Path, destination: Path, now=None):
    now = now or datetime.now(timezone.utc)
    metadata_path = source / "news_calendar.manifest.json"
    before = metadata_path.read_bytes()
    raw = (source / "news_calendar.csv").read_bytes()
    if before != metadata_path.read_bytes():
        raise ValueError("calendar export changed during read")
    metadata = json.loads(before)
    if metadata.get("source") != "MT5_ECONOMIC_CALENDAR" or metadata.get("timezone_confirmed") is not True:
        raise ValueError("calendar source/timezone unconfirmed")
    updated = aware_timestamp(metadata["updated_at_utc"])
    if not -timedelta(minutes=5) <= now - updated <= timedelta(hours=24):
        raise ValueError("calendar stale or future-dated")
    coverage_start = aware_timestamp(metadata["coverage_start_utc"])
    coverage_end = aware_timestamp(metadata["coverage_end_utc"])
    if not coverage_start <= now < now + timedelta(hours=24) <= coverage_end:
        raise ValueError("calendar coverage insufficient")
    rows = list(csv.DictReader(io.StringIO(raw.decode("utf-8-sig"))))
    if not rows or len(rows) != metadata["rows"]:
        raise ValueError("calendar empty or export pair incomplete")
    for row in rows:
        if None in row:
            raise ValueError("calendar CSV contains excess columns")
        start, end, _ = event_interval(row)
        if not coverage_start <= start <= end <= coverage_end:
            raise ValueError("calendar event outside coverage")
        if abs((updated - aware_timestamp(row["updated_at"])).total_seconds()) > 60:
            raise ValueError("calendar export version mismatch")
        if row["currency"] not in {"USD", "EUR", "JPY"} or row["impact"] != "HIGH":
            raise ValueError("calendar event identity invalid")
    if destination.exists() and destination.read_bytes() == raw:
        return {"status": "UNCHANGED", "rows": len(rows), "updated_at": updated.isoformat()}
    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary = destination.with_suffix(".csv.tmp")
    temporary.write_bytes(raw)
    os.replace(temporary, destination)
    return {"status": "UPDATED", "rows": len(rows), "updated_at": updated.isoformat()}


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("--input-dir", type=Path, required=True)
    parser.add_argument("--output", type=Path, default=Path("data/news/high_impact_events.csv"))
    arguments = parser.parse_args()
    print(json.dumps(sync_news(arguments.input_dir, arguments.output)))
