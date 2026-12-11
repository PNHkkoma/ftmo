import argparse
import json
import sys
from pathlib import Path

from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
from app.db.models import Signal


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Summarize persisted SHADOW decisions without placing orders"
    )
    parser.add_argument("--database-url", required=True)
    parser.add_argument("--output", type=Path, default=Path("reports/shadow.json"))
    args = parser.parse_args()
    with Session(create_engine(args.database_url)) as db:
        rows = db.scalars(
            select(Signal)
            .where(Signal.execution_mode == "SHADOW")
            .order_by(Signal.timestamp)
        ).all()
    decisions: dict[str, int] = {}
    models: dict[str, int] = {}
    for row in rows:
        decisions[row.final_decision] = decisions.get(row.final_decision, 0) + 1
        if row.model_id:
            models[row.model_id] = models.get(row.model_id, 0) + 1
    report = {
        "mode": "SHADOW",
        "from": rows[0].timestamp.isoformat() if rows else None,
        "to": rows[-1].timestamp.isoformat() if rows else None,
        "decisions": decisions,
        "models": models,
        "performance_claim": None,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
