import hashlib
import json
import re
from datetime import timedelta, timezone
from pathlib import Path

import numpy as np
import pandas as pd

REQUIRED = {"time", "open", "high", "low", "close", "tick_volume"}


def validate_bars(frame: pd.DataFrame) -> pd.DataFrame:
    missing = REQUIRED - set(frame.columns)
    if missing:
        raise ValueError(f"missing columns: {sorted(missing)}")
    if frame.empty or frame.time.isna().any():
        raise ValueError("empty history or missing timestamps")
    if frame.time.duplicated().any() or not frame.time.is_monotonic_increasing:
        raise ValueError("timestamps invalid")
    numeric = frame[["open", "high", "low", "close", "tick_volume"]].to_numpy(dtype=float)
    if not np.isfinite(numeric).all() or (numeric[:, :4] <= 0).any() or (numeric[:, 4] < 0).any():
        raise ValueError("non-finite, non-positive prices or negative volume")
    if ((frame.low > frame[["open", "close"]].min(axis=1)) | (frame.high < frame[["open", "close"]].max(axis=1))).any():
        raise ValueError("impossible OHLC")
    return frame


def aware_utc(values) -> pd.DatetimeIndex:
    strings = [str(value) for value in values]
    if not all(re.search(r"(?:Z|[+-]\d{2}:?\d{2})$", value) for value in strings):
        raise ValueError("AMBIGUOUS_TIMEZONE: explicit UTC/offset required")
    return pd.DatetimeIndex(pd.to_datetime(strings, utc=True, format="mixed", errors="raise"))


def load_bars(path: Path) -> pd.DataFrame:
    frame = pd.read_csv(path)
    if "time" not in frame:
        raise ValueError("missing time column")
    frame["time"] = aware_utc(frame.time)
    return validate_bars(frame)


def normalize_export(
    csv_path: Path, manifest_path: Path, symbol: str, timeframe: str, *, quarantine_dst: bool = False
) -> tuple[pd.DataFrame, dict]:
    """Never silently interpret MT5 broker wall time as UTC."""
    durations = {"M15": 15, "H1": 60, "H4": 240}
    if timeframe not in durations:
        raise ValueError("unsupported timeframe")
    from app.domain.instruments import get_instrument

    instrument = get_instrument(symbol)
    if quarantine_dst and symbol != "BTCUSD":
        raise ValueError("DST_QUARANTINE_BTC_RESEARCH_ONLY")
    before = (csv_path.stat().st_mtime_ns, manifest_path.stat().st_mtime_ns)
    manifest = json.loads(manifest_path.read_text(encoding="utf-8-sig"))
    if manifest.get("symbol") != symbol or manifest.get("timeframe") != timeframe:
        raise ValueError("EXPORT_IDENTITY_MISMATCH")
    if manifest.get("timezone_confirmed") is not True:
        raise ValueError("BROKER_TIMEZONE_UNCONFIRMED")
    zone = manifest.get("broker_timezone", "UNCONFIRMED")
    frame = pd.read_csv(csv_path)
    if manifest.get("timestamp_semantics") != "broker_wall_time" or "broker_time" not in frame:
        raise ValueError("EXPORT_TIMESTAMP_SEMANTICS_MISMATCH")
    wall = pd.DatetimeIndex(pd.to_datetime(frame.broker_time, format="mixed", errors="raise"))
    if wall.tz is not None:
        raise ValueError("broker_wall_time must be naive before explicit conversion")
    source_rows = len(frame)
    if source_rows == 0 or source_rows != manifest.get("rows"):
        raise ValueError("EXPORT_ROW_COUNT_MISMATCH")
    last_closed = pd.Timestamp(manifest.get("last_closed_broker_time"))
    if pd.isna(last_closed) or last_closed != wall[-1]:
        raise ValueError("EXPORT_LAST_CLOSED_TIME_MISMATCH")
    # Validate prices, original ordering and spread before quarantining any row.
    frame["time"] = wall
    validate_bars(frame)
    if {"spread_points", "point", "pip_size"} - set(frame):
        raise ValueError("MISSING_BROKER_SPREAD_SPEC")
    specs = frame[["spread_points", "point", "pip_size"]].to_numpy(dtype=float)
    if not np.isfinite(specs).all() or (specs[:, 0] < 0).any() or (specs[:, 1:] <= 0).any():
        raise ValueError("INVALID_BROKER_SPREAD_SPEC")
    if not np.allclose(frame.pip_size, instrument.pip_size, rtol=1e-8, atol=0):
        raise ValueError("PIP_SIZE_MISMATCH")
    dst_policy = "NaT" if quarantine_dst else "raise"
    if zone == "UTC":
        utc = wall.tz_localize("UTC")
    elif zone == "FIXED":
        offset = manifest.get("fixed_utc_offset_minutes")
        if not isinstance(offset, int) or isinstance(offset, bool) or abs(offset) > 840:
            raise ValueError("INVALID_FIXED_UTC_OFFSET")
        utc = wall.tz_localize(timezone(timedelta(minutes=offset))).tz_convert("UTC")
    elif zone == "FTMO_NY_CLOSE":
        utc = (
            (wall - pd.Timedelta(hours=7))
            .tz_localize("America/New_York", ambiguous=dst_policy, nonexistent=dst_policy)
            .tz_convert("UTC")
        )
    elif zone == "EU_EET_EEST":
        utc = wall.tz_localize("Europe/Helsinki", ambiguous=dst_policy, nonexistent=dst_policy).tz_convert("UTC")
    else:
        raise ValueError("UNSUPPORTED_OR_UNCONFIRMED_BROKER_TIMEZONE")
    frame["time"] = utc
    removed = utc.isna()
    if removed[-1]:
        raise ValueError("LATEST_EXPORT_BAR_DST_UNRESOLVED")
    if int(removed.sum()) > min(1000, source_rows * .01):
        raise ValueError("EXCESSIVE_DST_QUARANTINE")
    quarantined = [stamp.isoformat() for stamp in wall[removed]]
    frame = validate_bars(frame.loc[~removed].reset_index(drop=True))
    exported = aware_utc([manifest["exported_at_utc"]])[0]
    if (frame.time + pd.Timedelta(minutes=durations[timeframe]) > exported).any():
        raise ValueError("UNCLOSED_EXPORT_BAR")
    frame["spread_pips"] = frame.spread_points * frame.point / instrument.pip_size
    after = (csv_path.stat().st_mtime_ns, manifest_path.stat().st_mtime_ns)
    if before != after:
        raise ValueError("EXPORT_CHANGED_DURING_READ")
    return frame, {
        "symbol": symbol,
        "timeframe": timeframe,
        "rows": len(frame),
        "source_rows": source_rows,
        "quarantined_dst_rows": len(quarantined),
        "quarantined_broker_times": quarantined,
        "timestamp_policy": "BTC_RESEARCH_DST_QUARANTINE" if quarantine_dst else "STRICT",
        "first_utc": frame.time.iloc[0].isoformat(),
        "last_utc": frame.time.iloc[-1].isoformat(),
        "broker_timezone": zone,
        "timezone_confirmed": True,
        "exported_at_utc": exported.isoformat(),
        "source_hash": dataset_hash(csv_path),
        "manifest_hash": dataset_hash(manifest_path),
        "normalized_content_hash": hashlib.sha256(
            pd.util.hash_pandas_object(
                frame[["time", "open", "high", "low", "close", "tick_volume", "spread_pips"]], index=False
            ).values.tobytes()
        ).hexdigest(),
    }


def dataset_hash(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()
