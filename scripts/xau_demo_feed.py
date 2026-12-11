"""Export XAUUSD demo bars, sampled quotes and the current USD calendar from the API host."""

import argparse
import csv
import json
from datetime import datetime, timedelta, timezone

from sqlalchemy import select, text

from app.config import get_settings
from app.db.models import MarketBar, TelemetrySample
from app.db.session import SessionLocal
from app.domain.news_calendar import event_interval
from app.ml.features import TIMEFRAME_DURATION, WINDOWS
from app.risk.news_guard import news_allowed

SYMBOL = "XAUUSD"


def json_value(value):
    if isinstance(value, datetime):
        return value.isoformat()
    raise TypeError(type(value).__name__)


def snapshot(since: datetime) -> dict:
    now = datetime.now(timezone.utc)
    if since.tzinfo is None or not now - timedelta(days=2) <= since < now:
        raise ValueError("Use a timezone-aware start within the last two days")
    with SessionLocal() as db:
        db.execute(text("SET TRANSACTION READ ONLY"))
        demo = select(TelemetrySample).where(
            TelemetrySample.payload["is_demo"].as_boolean().is_(True),
            TelemetrySample.payload["terminal_connected"].as_boolean().is_(True),
            TelemetrySample.timestamp >= since,
            TelemetrySample.timestamp <= now,
        )
        newest = db.scalar(demo.order_by(TelemetrySample.timestamp.desc()).limit(1))
        if newest is None:
            return {"captured_at": now, "since": since, "connection": "NO_CONNECTED_DEMO_SAMPLE"}
        telemetry = db.scalars(
            demo.where(TelemetrySample.account_hash == newest.account_hash).order_by(TelemetrySample.timestamp)
        ).all()
        bars = {}
        for timeframe, step in TIMEFRAME_DURATION.items():
            count = WINDOWS[timeframe] + int((now - since) / step) + 3
            recent = db.scalars(
                select(MarketBar)
                .where(
                    MarketBar.symbol == SYMBOL,
                    MarketBar.timeframe == timeframe,
                    MarketBar.open_time_utc <= now - step,
                    MarketBar.ingested_at <= now,
                )
                .order_by(MarketBar.open_time_utc.desc())
                .limit(count)
            ).all()
            bars[timeframe] = [
                {
                    "time": bar.open_time_utc, "ingested_at": bar.ingested_at,
                    "open": bar.open, "high": bar.high, "low": bar.low, "close": bar.close,
                    "tick_volume": bar.tick_volume,
                }
                for bar in reversed(recent)
            ]
        quotes = [
            {
                "sample_at": sample.timestamp, "tick_at": quote["timestamp_utc"],
                "bid": quote["bid"], "ask": quote["ask"], "session_open": quote.get("session_open"),
                "session_close_at": quote.get("session_close_utc"),
            }
            for sample in telemetry
            for quote in (sample.payload.get("observation") or {}).get("quotes", [])
            if quote.get("symbol") == SYMBOL
        ]

    settings = get_settings()
    calendar_allowed, calendar_status = news_allowed(now, settings, symbol=SYMBOL)
    interval_rows = []
    if settings.news_calendar_path.is_file():
        with settings.news_calendar_path.open(encoding="utf-8-sig", newline="") as handle:
            for event in csv.DictReader(handle):
                if event["currency"] != "USD" or event["impact"] != "HIGH":
                    continue
                try:
                    start, end, _ = event_interval(event)
                except (ValueError, KeyError, TypeError):
                    continue
                if start <= now + timedelta(hours=25) and end >= now - timedelta(hours=2):
                    interval_rows.append({"start": start, "end": end, "event": event.get("name", "")})
    return {
        "captured_at": now, "since": since, "connection": "CONNECTED_DEMO_SAMPLES",
        "bars": bars, "quotes": quotes, "live_calendar_allowed": calendar_allowed,
        "live_calendar_status": calendar_status, "live_usd_intervals": interval_rows,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--since", required=True, type=datetime.fromisoformat)
    print(json.dumps(snapshot(parser.parse_args().since), default=json_value, allow_nan=False))
