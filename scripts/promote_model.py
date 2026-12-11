import argparse
import hashlib
import json
import shutil
from pathlib import Path


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--model-id", required=True)
    p.add_argument("--evidence", type=Path, required=True)
    a = p.parse_args()
    root = Path("models")
    source = root / "challengers" / a.model_id
    meta = json.loads((source / "metadata.json").read_text())
    print(json.dumps(meta, indent=2))
    if not meta.get("metrics"):
        raise SystemExit("refusing promotion: evaluation metrics missing")
    evidence = json.loads(a.evidence.read_text(encoding="utf-8"))
    required = {
        "walk_forward_completed": True,
        "cost_stress_pass": True,
        "calibration_pass": True,
        "ftmo_breach_count": 0,
    }
    failures = [
        key for key, expected in required.items() if evidence.get(key) != expected
    ]
    if (
        int(evidence.get("oos_candidates", 0)) < 300
        or float(evidence.get("oos_expectancy_r", 0)) <= 0
    ):
        failures.append("oos_evidence")
    if failures:
        raise SystemExit(
            f"refusing promotion: evidence gates failed: {', '.join(failures)}"
        )
    if input(f"Type PROMOTE {a.model_id}: ") != f"PROMOTE {a.model_id}":
        raise SystemExit("cancelled")
    target = root / "champion"
    meta["promotion_evidence_hash"] = hashlib.sha256(
        a.evidence.read_bytes()
    ).hexdigest()
    meta["promotion_evidence"] = evidence
    shutil.copy2(source / "bundle.joblib", target / "bundle.joblib")
    (target / "metadata.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    registry = {"champion": a.model_id, "challengers": []}
    (root / "registry.json").write_text(json.dumps(registry, indent=2))


if __name__ == "__main__":
    main()
