"""Scheduled USD events and point-in-time MT5 releases for XAUUSD research."""

import csv
import json
from dataclasses import dataclass
from math import isfinite
from pathlib import Path

import numpy as np
import pandas as pd

NEWS_KINDS = ("CPI", "NFP", "FOMC")
SCHEDULE_FEATURES = ("minutes_to_news", "minutes_since_news", *(f"{kind.lower()}_near" for kind in NEWS_KINDS))
SURPRISE_FEATURES = tuple(
    column for kind in NEWS_KINDS for column in (f"{kind.lower()}_surprise", f"{kind.lower()}_available")
)
EVENT_CODES = {
    "consumer-price-index-mm": "CPI",
    "nonfarm-payrolls": "NFP",
    "nonfarm-payrolls-change": "NFP",
    "fed-interest-rate-decision": "FOMC",
    "federal-funds-rate": "FOMC",
}


@dataclass(frozen=True)
class ScheduledRelease:
    kind: str
    at: pd.Timestamp


@dataclass(frozen=True)
class Surprise:
    kind: str
    scheduled_at: pd.Timestamp
    available_at: pd.Timestamp
    value: float


def utc(value) -> pd.Timestamp:
    stamp = pd.Timestamp(value)
    if pd.isna(stamp) or stamp.tzinfo is None:
        raise ValueError("An explicitly timezone-aware timestamp is required")
    return stamp.tz_convert("UTC")


def load_schedule(path: Path, start: pd.Timestamp, end: pd.Timestamp) -> tuple[list[ScheduledRelease], list[str]]:
    content = json.loads(path.read_text(encoding="utf-8-sig"))
    zone = content["timezone"]
    coverage_start = pd.Timestamp(content["coverage_start"], tz=zone)
    coverage_end = pd.Timestamp(content["coverage_end_exclusive"], tz=zone)
    # A UTC period can begin up to one local trading day before the first event date.
    if start < coverage_start - pd.Timedelta(days=1) or end >= coverage_end:
        raise ValueError("Research period exceeds the supplied calendar coverage")
    if set(content["series"]) != set(NEWS_KINDS):
        raise ValueError("Calendar must specify CPI, NFP and FOMC coverage")
    events = [
        ScheduledRelease(kind, pd.Timestamp(f"{day} {clock}", tz=zone).tz_convert("UTC"))
        for kind, series in content["series"].items()
        for day in series["dates"]
        for clock in series["local_times"]
    ]
    if len(set(events)) != len(events) or not events:
        raise ValueError("Calendar is empty or has duplicate events")
    if any(event.at < coverage_start or event.at >= coverage_end for event in events):
        raise ValueError("Calendar event lies outside declared coverage")
    return sorted(events, key=lambda event: event.at), content["sources"]


def optional_number(raw: str) -> float | None:
    if raw == "":
        return None
    value = float(raw)
    if not isfinite(value):
        raise ValueError("Invalid news observation value")
    return value


def load_surprises(path: Path | None) -> list[Surprise]:
    """Use the last pre-release forecast and the first actual received near publication."""
    if path is None:
        return []
    forecasts: dict[tuple[str, str, pd.Timestamp], float] = {}
    seen_actuals = set()
    surprises = []
    with path.open(encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        expected = {"event_code", "value_id", "period", "scheduled_utc", "received_utc", "forecast", "actual"}
        if not expected.issubset(reader.fieldnames or ()):
            raise ValueError("Unexpected research news journal schema")
        rows = list(reader)
    if any(None in row or any(row[column] is None for column in expected) for row in rows):
        raise ValueError("Incomplete research news journal")
    rows.sort(key=lambda row: utc(row["received_utc"]))
    for row in rows:
        kind = EVENT_CODES.get(row["event_code"].strip().lower())
        if kind is None:
            continue
        event_time = utc(row["scheduled_utc"])
        received = utc(row["received_utc"])
        key = (row["value_id"], row["period"], event_time)
        forecast = optional_number(row["forecast"])
        actual = optional_number(row["actual"])
        if actual is None and forecast is not None and received < event_time and key not in seen_actuals:
            forecasts[key] = forecast
        if actual is None or key in seen_actuals:
            continue
        seen_actuals.add(key)
        if key in forecasts and event_time <= received <= event_time + pd.Timedelta(minutes=15):
            surprises.append(Surprise(kind, event_time, received, actual - forecasts[key]))
    return surprises


def news_context(
    decisions: pd.DatetimeIndex, events: list[ScheduledRelease], surprises: list[Surprise]
) -> pd.DataFrame:
    frame = pd.DataFrame(index=decisions)
    minutes = pd.Timedelta(minutes=1)

    def nearest(kind_events):
        before = np.full(len(decisions), np.inf)
        after = np.full(len(decisions), np.inf)
        for stamp in kind_events:
            delta = np.asarray((stamp - decisions) / minutes)
            before = np.minimum(before, np.where(delta >= 0, delta, np.inf))
            after = np.minimum(after, np.where(delta <= 0, -delta, np.inf))
        return before, after

    before, after = nearest([event.at for event in events])
    frame["minutes_to_news"] = np.minimum(before, 120)
    frame["minutes_since_news"] = np.minimum(after, 120)
    # Prevent known events from occurring during a 60-minute position.
    frame["calendar_block"] = (before <= 60) | (after <= 15)
    for kind in NEWS_KINDS:
        name = kind.lower()
        earlier, later = nearest([event.at for event in events if event.kind == kind])
        frame[f"{name}_near"] = (np.minimum(earlier, later) <= 60).astype(float)
        frame[f"{name}_surprise"] = 0.0
        frame[f"{name}_available"] = 0.0
        for shock in sorted((item for item in surprises if item.kind == kind), key=lambda item: item.available_at):
            valid = (decisions >= shock.available_at) & (decisions <= shock.scheduled_at + 60 * minutes)
            frame.loc[valid, f"{name}_surprise"] = shock.value
            frame.loc[valid, f"{name}_available"] = 1.0
    return frame
