"""Sequential, fail-closed research retraining daemon. Never promotes or trades."""

import argparse
import hashlib
import json
import os
import sys
import time
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import pandas as pd
from build_dataset import build_candidate_dataset
from train_models import bounded_threads, train_candidate

from app.domain.instruments import get_instrument
from app.ml import FEATURE_SCHEMA_VERSION
from app.ml.dataset import dataset_hash, normalize_export


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def atomic_json(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + f".{os.getpid()}.tmp")
    temporary.write_text(
        json.dumps(payload, indent=2, allow_nan=False), encoding="utf-8"
    )
    temporary.replace(path)


@contextmanager
def training_lock(path: Path):
    """OS releases the advisory lock even after process death/reboot."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a+b") as handle:
        if os.name == "nt":
            import msvcrt

            if path.stat().st_size == 0:
                handle.write(b"0")
                handle.flush()
            handle.seek(0)
            try:
                msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
            except OSError as exc:
                raise RuntimeError("ANOTHER_TRAINER_IS_RUNNING") from exc
            try:
                yield
            finally:
                handle.seek(0)
                msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
        else:
            import fcntl

            try:
                fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
            except OSError as exc:
                raise RuntimeError("ANOTHER_TRAINER_IS_RUNNING") from exc
            try:
                yield
            finally:
                fcntl.flock(handle.fileno(), fcntl.LOCK_UN)


def _costs(path: Path | None, symbol: str) -> dict:
    defaults = {
        "commission_pips": 0.0,
        "slippage_pips": 5.0 if symbol == "BTCUSD" else (1.0 if symbol == "XAUUSD" else 0.1),
        "cost_model_confirmed": False,
        "commission_rate_per_side": .0004 if symbol == "BTCUSD" else 0.0,
    }
    if path is None:
        return defaults
    config = json.loads(path.read_text(encoding="utf-8"))
    item = config.get(symbol, {})
    return {
        "commission_pips": float(
            item.get("commission_pips", defaults["commission_pips"])
        ),
        "slippage_pips": float(item.get("slippage_pips", defaults["slippage_pips"])),
        "cost_model_confirmed": item.get("confirmed") is True,
        "commission_rate_per_side": float(item.get("commission_rate_per_side", defaults["commission_rate_per_side"])),
    }


def _pipeline_fingerprint() -> str:
    project = Path(__file__).resolve().parents[1]
    files = [
        Path(__file__),
        project / "scripts/build_dataset.py",
        project / "scripts/train_models.py",
    ]
    files.extend(sorted((project / "backend/app/ml").glob("*.py")))
    files.extend(sorted((project / "backend/app/strategy").glob("*_v2.py")))
    digest = hashlib.sha256()
    for path in files:
        digest.update(dataset_hash(path).encode())
    return digest.hexdigest()


def process_symbol(args, symbol: str, status: dict) -> dict:
    get_instrument(symbol)
    csv_paths = [args.input_dir / f"{symbol}_{tf}.csv" for tf in ("M15", "H1", "H4")]
    manifests = [
        args.input_dir / f"{symbol}_{tf}.manifest.json" for tf in ("M15", "H1", "H4")
    ]
    missing = [path.name for path in csv_paths + manifests if not path.is_file()]
    if missing:
        return {
            "state": "WAITING_FOR_MT5_EXPORT",
            "missing_files": missing,
            "updated_at_utc": utc_now(),
        }
    normalized, reports = [], []
    for timeframe, csv_path, manifest in zip(
        ("M15", "H1", "H4"), csv_paths, manifests, strict=True
    ):
        frame, report = normalize_export(csv_path, manifest, symbol, timeframe, quarantine_dst=symbol == "BTCUSD")
        normalized.append(frame)
        reports.append(report)
    now = pd.Timestamp.now(tz="UTC")
    if now - normalized[0].time.iloc[-1] > pd.Timedelta(days=7):
        raise ValueError("LATEST_M15_HISTORY_STALE: no closed bars in the last 7 days")
    if any(
        pd.Timestamp(report["exported_at_utc"]) > now + pd.Timedelta(minutes=5)
        for report in reports
    ):
        raise ValueError("FUTURE_EXPORT_TIMESTAMP")
    costs = _costs(args.cost_config, symbol)
    identities = [
        {
            "source_hash": report["normalized_content_hash"],
            "timezone": report["broker_timezone"],
        }
        for report in reports
    ]
    fingerprint = hashlib.sha256(
        json.dumps(
            {
                "sources": identities,
                "costs": costs,
                "schema": FEATURE_SCHEMA_VERSION,
                "pipeline_hash": _pipeline_fingerprint(),
            },
            sort_keys=True,
        ).encode()
    ).hexdigest()
    state_path = args.data_dir / symbol / "state.json"
    if state_path.is_file():
        previous = json.loads(state_path.read_text(encoding="utf-8"))
        if previous.get("input_fingerprint") == fingerprint:
            return {
                **previous,
                "state": "UNCHANGED_REAL_HISTORY",
                "checked_at_utc": utc_now(),
            }
    model_id = (
        datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ") + "-" + fingerprint[:12]
    )
    snapshot = args.data_dir / symbol / "snapshots" / model_id
    snapshot.mkdir(parents=True, exist_ok=False)
    for timeframe, frame, report in zip(
        ("M15", "H1", "H4"), normalized, reports, strict=True
    ):
        frame.to_parquet(snapshot / f"{timeframe}.parquet", index=False)
        atomic_json(snapshot / f"{timeframe}.quality.json", report)
    status["symbols"][symbol] = {
        "state": "BUILDING_DATASET",
        "input_fingerprint": fingerprint,
        "started_at_utc": utc_now(),
    }
    atomic_json(args.status_path, status)
    dataset = build_candidate_dataset(
        *normalized,
        symbol,
        commission_pips=costs["commission_pips"],
        slippage_pips=costs["slippage_pips"],
        commission_rate_per_side=costs["commission_rate_per_side"],
    )
    dataset_path = snapshot / "candidates.parquet"
    dataset.to_parquet(dataset_path, index=False)
    status["symbols"][symbol] = {
        "state": "TRAINING_CANDIDATE",
        "candidate_rows": len(dataset),
        "started_at_utc": utc_now(),
    }
    atomic_json(args.status_path, status)
    result = train_candidate(
        dataset_path, model_id, symbol, args.models_root, args.threads, **costs
    )
    summary = {
        "state": "CANDIDATE_TRAINED_NOT_PROMOTED",
        "symbol": symbol,
        "model_id": model_id,
        "candidate_path": result["candidate_path"],
        "candidate_rows": len(dataset),
        "input_fingerprint": fingerprint,
        "eligibility": result["eligibility"],
        "metrics": result["metrics"],
        "source_quality": reports,
        "updated_at_utc": utc_now(),
    }
    atomic_json(state_path, summary)
    return summary


def refresh_pullback(args, status):
    """Publish after all four results settle, under the existing trainer lock."""
    if not all(s.get("model_id") and s.get("state") in
               {"CANDIDATE_TRAINED_NOT_PROMOTED", "UNCHANGED_REAL_HISTORY"} for s in status["symbols"].values()):
        return {"state": "SKIPPED_INCOMPLETE_SNAPSHOTS"}
    try:
        from replay_pullback import PROJECT, report_for, write_report

        report = report_for(PROJECT, data_dir=args.data_dir, models_dir=args.models_root, status_path=args.status_path)
        if report["dashboard"] is None:
            return {"state": "NO_COMMON_HOLDOUT"}
        output = getattr(args, "pullback_report", None) or args.status_path.parent.parent / "pullback-replay.json"
        write_report(report, output)
        return {"state": "UPDATED", "cycle_utc": status["completed_at_utc"]}
    except Exception as exc:  # An invalid research report must never discard training results or the last valid replay.
        return {"state": "BLOCKED", "error_type": type(exc).__name__, "reason": str(exc)}


def run_cycle(args) -> dict:
    status = {
        "started_at_utc": utc_now(),
        "role": "RESEARCH_ONLY",
        "auto_promotion": False,
        "trading_enabled_by_trainer": False,
        "threads": args.threads,
        "symbols": {},
    }
    with training_lock(args.data_dir / "trainer.lock"):
        atomic_json(args.status_path, status)
        for symbol in args.symbols:
            try:
                status["symbols"][symbol] = process_symbol(args, symbol, status)
            except Exception as exc:  # noqa: BLE001 - one malformed symbol must not kill the research daemon
                # No account credentials or environment dumps are included in reports.
                status["symbols"][symbol] = {
                    "state": "BLOCKED",
                    "reason": str(exc),
                    "error_type": type(exc).__name__,
                    "updated_at_utc": utc_now(),
                }
            atomic_json(args.status_path, status)
        status["completed_at_utc"] = utc_now()
        atomic_json(args.status_path, status)
        if set(args.symbols) == {"BTCUSD", "EURUSD", "USDJPY", "XAUUSD"}:
            status["pullback_replay"] = refresh_pullback(args, status)
            atomic_json(args.status_path, status)
    return status


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input-dir", type=Path, default=Path("data/mt5-inbox"))
    parser.add_argument("--symbols", default="XAUUSD,USDJPY,EURUSD")
    parser.add_argument("--data-dir", type=Path, default=Path("data/processed"))
    parser.add_argument("--models-root", type=Path, default=Path("models"))
    parser.add_argument(
        "--status-path", type=Path, default=Path("reports/auto_train/status.json")
    )
    parser.add_argument("--pullback-report", type=Path,
                        help="Default: pullback-replay.json in the parent of the training status directory")
    parser.add_argument("--cost-config", type=Path)
    parser.add_argument("--threads", type=int, default=8)
    parser.add_argument("--interval-seconds", type=int, default=21600)
    parser.add_argument("--once", action="store_true")
    args = parser.parse_args()
    args.threads = bounded_threads(args.threads)
    args.symbols = list(
        dict.fromkeys(
            item.strip().upper() for item in args.symbols.split(",") if item.strip()
        )
    )
    if not args.symbols or args.interval_seconds < 300:
        parser.error("symbols required; minimum interval is 300 seconds")
    for symbol in args.symbols:
        get_instrument(symbol)
    while True:
        try:
            result = run_cycle(args)
            print(
                json.dumps(
                    {
                        "completed_at_utc": result["completed_at_utc"],
                        "symbols": {
                            symbol: value["state"]
                            for symbol, value in result["symbols"].items()
                        },
                    },
                    allow_nan=False,
                ),
                flush=True,
            )
        except RuntimeError as exc:
            print(json.dumps({"state": "SKIPPED", "reason": str(exc)}), flush=True)
        if args.once:
            break
        # Service sleep, not a tool wait: SIGTERM releases lock, restart is safe.
        time.sleep(args.interval_seconds)


if __name__ == "__main__":
    main()
