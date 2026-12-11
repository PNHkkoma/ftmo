"""Local operational monitoring; never logs credentials or changes trading mode."""

import csv
import json
import os
import shutil
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from urllib.request import Request, urlopen

from import_mt5_news import sync_news


def env_values(path):
    result = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        key, sep, value = line.strip().partition("=")
        if sep and not key.startswith("#"):
            result[key] = value.strip().strip("\"'")
    return result


def inspect_host(root=Path("/opt/ftmo")):
    now = datetime.now(timezone.utc)
    result = {"checked_at": now.isoformat(), "mode": "UNKNOWN", "warnings": []}
    result["disk_free_gb"] = round(shutil.disk_usage(root).free / 1024**3, 2)
    if result["disk_free_gb"] < 20:
        result["warnings"].append("DISK_FREE_BELOW_20GB")
    env = env_values(root / ".env")
    result["mode"] = env.get("EXECUTION_MODE", "UNKNOWN")
    try:
        result["news_import"] = sync_news(
            Path(env.get("MT5_HISTORY_DIR", str(root / "data/mt5-inbox"))),
            root / "data/news/high_impact_events.csv",
            now,
        )
    except (OSError, ValueError, KeyError, TypeError, csv.Error) as exc:
        result["news_import"] = {"status": "NOT_UPDATED", "reason": type(exc).__name__}
        result["warnings"].append("MT5_NEWS_EXPORT_NOT_READY")
    for endpoint in ("health", "v1/readiness"):
        request = Request(
            f"http://127.0.0.1:8000/{endpoint}", headers={"X-Bot-Secret": env["API_SHARED_SECRET"]}
        )
        try:
            with urlopen(request, timeout=10) as response:
                payload = json.load(response)
            # Readiness must contain only operational diagnostics, not secrets.
            result[endpoint.replace("/", "_")] = payload
        except (OSError, ValueError, KeyError) as exc:
            result["warnings"].append(f"{endpoint}: {type(exc).__name__}")
    services = {}
    for name in ("ftmo-display", "ftmo-desktop", "ftmo-vnc", "ftmo-mt5", "docker"):
        check = subprocess.run(
            ["systemctl", "is-active", name], capture_output=True, text=True, timeout=10, check=False
        )
        services[name] = check.stdout.strip()
        if check.returncode:
            result["warnings"].append(f"{name}: NOT_ACTIVE")
    result["services"] = services
    trainer_status = root / "reports" / "auto_train" / "status.json"
    if trainer_status.is_file():
        result["trainer_status_age_seconds"] = max(0, int(now.timestamp() - trainer_status.stat().st_mtime))
        if result["trainer_status_age_seconds"] > 26 * 3600:
            result["warnings"].append("TRAINER_STATUS_STALE")
    else:
        result["warnings"].append("TRAINER_STATUS_NOT_YET_CREATED")
    return result


def main():
    root = Path("/opt/ftmo")
    report = inspect_host(root)
    folder = root / "reports"
    folder.mkdir(exist_ok=True)
    temporary = folder / "host-health.json.tmp"
    temporary.write_text(json.dumps(report, indent=2), encoding="utf-8")
    os.replace(temporary, folder / "host-health.json")
    print(json.dumps({"checked_at": report["checked_at"], "warnings": report["warnings"]}))


if __name__ == "__main__":
    main()
