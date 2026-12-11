"""Print local operational reports without credentials or account identifiers."""

import json
from pathlib import Path


def main():
    root = Path(__file__).resolve().parents[1]
    health_path = root / "reports/host-health.json"
    training_path = root / "reports/auto_train/status.json"
    if not health_path.is_file():
        print("No host report yet. On the VPS run: python3 scripts/host_health.py")
        return
    health = json.loads(health_path.read_text(encoding="utf-8"))
    ready = health.get("v1_readiness", {})
    print(f"Checked: {health.get('checked_at', 'unknown')}")
    print(f"Mode: {health.get('mode', 'UNKNOWN')} | auto_entry_ready: {ready.get('auto_entry_ready', False)}")
    print(f"Fresh demo connections: {ready.get('fresh_demo_account_count', 0)}")
    print(f"Disk free: {health.get('disk_free_gb', '?')} GiB")
    for name, state in health.get("services", {}).items():
        print(f"  {name}: {state}")
    for warning in health.get("warnings", []):
        print(f"WARNING: {warning}")
    for blocker in ready.get("blockers", []):
        print(f"ENTRY BLOCK: {blocker}")
    training = json.loads(training_path.read_text(encoding="utf-8")) if training_path.is_file() else {}
    for symbol, state in ready.get("symbols", {}).items():
        bars = ", ".join(f"{tf}={data.get('count', 0)}" for tf, data in state.get("bars", {}).items())
        model = training.get("symbols", {}).get(symbol, {})
        print(f"\n{symbol}: bars {bars}")
        print(f"  Training: {model.get('state', 'NO_REPORT')}")
        print(f"  Champion: {state.get('champion_id') or 'NOT_PROMOTED'}")
        metrics = model.get("metrics", {})
        if metrics:
            selected = metrics.get("selected_strategy", {})
            print(f"  Candidate rows: {model.get('candidate_rows', '?')}")
            print(f"  Holdout selected trades: {selected.get('selected_trades', '?')}")
            print(f"  Holdout mean net R: {selected.get('mean_net_r')}")
            print(f"  Holdout primary AUC: {metrics.get('primary', {}).get('roc_auc')}")
        for blocker in state.get("blockers", []):
            print(f"  ENTRY BLOCK: {blocker}")
        for blocker in model.get("eligibility", {}).get("blockers", []):
            print(f"  MODEL BLOCK: {blocker}")
    print("\nTraining success is not evidence of profitability. This command never enables orders.")


if __name__ == "__main__":
    main()
