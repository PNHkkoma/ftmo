import argparse
import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
from app.db.models import ExecutionModeHistory
from app.db.session import SessionLocal
from app.domain.enums import ExecutionMode
from app.services.journal import account_hash


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--from", dest="old", type=ExecutionMode, required=True)
    p.add_argument("--to", type=ExecutionMode, required=True)
    p.add_argument("--account", required=True)
    p.add_argument("--reason", required=True)
    a = p.parse_args()
    if a.old.next_mode() != a.to:
        raise SystemExit("mode transitions must be adjacent")
    snapshot = {"warnings": ["verify readiness report manually"]}
    print(json.dumps(snapshot, indent=2))
    if (
        input(f"Type PROMOTE {a.old.value} TO {a.to.value}: ")
        != f"PROMOTE {a.old.value} TO {a.to.value}"
    ):
        raise SystemExit("cancelled")
    payload = f"{a.old}|{a.to}|{a.account}|{a.reason}|{datetime.now(timezone.utc).isoformat()}"
    snapshot["record_hash"] = hashlib.sha256(payload.encode()).hexdigest()
    with SessionLocal() as db:
        db.add(
            ExecutionModeHistory(
                from_mode=a.old.value,
                to_mode=a.to.value,
                account_hash=account_hash(a.account),
                actor="local-cli",
                timestamp=datetime.now(timezone.utc),
                reason=a.reason,
                metrics_snapshot_json=snapshot,
            )
        )
        db.commit()
    print("recorded; update EXECUTION_MODE manually and restart after validation")


if __name__ == "__main__":
    main()
