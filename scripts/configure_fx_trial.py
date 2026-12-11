"""Enable the bounded EURUSD/USDJPY rule trial on the known FTMO demo only.

This tool must run with MT5 stopped because the active chart profile holds the
EA inputs.  It never changes live-trading or model-promotion controls.
"""

import argparse
import os
import re
import subprocess
from pathlib import Path


def atomic(path: Path, content: str, encoding: str) -> None:
    temporary = path.with_name(path.name + ".fx.tmp")
    descriptor = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(descriptor, "w", encoding=encoding, newline="\r\n" if encoding == "utf-16" else "\n") as stream:
        stream.write(content)
    os.replace(temporary, path)
    if os.name != "nt":
        import pwd

        user = pwd.getpwnam("ftmodeploy")
        os.chown(path, user.pw_uid, user.pw_gid)
        os.chmod(path, 0o600)


def set_input(text: str, key: str, value: str) -> str:
    pattern = rf"(?m)^{re.escape(key)}=.*$"
    if re.search(pattern, text):
        return re.sub(pattern, f"{key}={value}", text)
    return text.replace("</inputs>", f"{key}={value}\n</inputs>")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--stage", choices=["collect", "demo"], required=True)
    parser.add_argument(
        "--confirm-conservative-cost-reserve",
        action="store_true",
        help="Enable the 25%% FX sizing reserve required for the bounded demo trial.",
    )
    args = parser.parse_args()
    active = subprocess.run(
        ["systemctl", "is-active", "ftmo-mt5"], capture_output=True, text=True, check=False
    ).stdout.strip()
    if active != "inactive":
        raise SystemExit("STOP_MT5_BEFORE_CONFIGURING")

    root = Path("/opt/ftmo")
    terminal = Path("/home/ftmodeploy/.mt5/drive_c/MT5")
    env_path = root / ".env"
    rows = env_path.read_text(encoding="utf-8").splitlines()
    values = dict(row.split("=", 1) for row in rows if "=" in row and not row.startswith("#"))
    if (
        values.get("ALLOWED_ACCOUNTS") != "1514532782"
        or values.get("LIVE_TRADING", "").lower() != "false"
        or values.get("DEMO_ONLY", "").lower() != "true"
        or values.get("AUTO_PROMOTION", "").lower() != "false"
    ):
        raise SystemExit("UNEXPECTED_ACCOUNT_OR_MODE")

    mode = "DEMO_AUTO" if args.stage == "demo" else "DRY_RUN"
    changes = {
        "SYMBOLS": "BTCUSD,XAUUSD,USDJPY,EURUSD",
        "TRAIN_SYMBOLS": "BTCUSD,XAUUSD,USDJPY,EURUSD",
        "FX_RULE_TRIAL_ENABLED": "true",
        "FX_TRIAL_COST_RESERVE_CONFIRMED": str(args.confirm_conservative_cost_reserve).lower(),
        "FX_RULE_TRIAL_RISK_PCT": "0.02",
        "FX_RULE_TRIAL_CASH_CAP": "10",
        "EXECUTION_MODE": mode,
    }
    rows = [row for row in rows if row.partition("=")[0] not in changes]
    rows.extend(f"{key}={value}" for key, value in changes.items())

    profiles = terminal / "MQL5/Profiles/Charts/FTMO-DEMO"
    matches = [(path, path.read_text(encoding="utf-16")) for path in profiles.glob("*.chr")]
    matches = [(path, text) for path, text in matches if "name=FtmoBridgeEA" in text]
    if len(matches) != 1:
        raise SystemExit("EXPECTED_ONE_MASTER_EA")
    chart, text = matches[0]
    inputs = {
        "InputSymbols": changes["SYMBOLS"],
        "FxRuleTrialEnabled": "true",
        "FxCostReserveConfirmed": str(args.confirm_conservative_cost_reserve).lower(),
        "FxTrialSizingReservePct": "0.25",
        "ExecutionMode": mode,
        "ExecutionEnabled": "true" if args.stage == "demo" else "false",
        "ReviewedEntryLockRecovery": "false",
        "AutoRecoverOrphanEntryLock": "true",
    }
    for key, value in inputs.items():
        text = set_input(text, key, value)
    atomic(env_path, "\n".join(rows) + "\n", "utf-8")
    atomic(chart, text, "utf-16")
    print("FX_STAGE_CONFIGURED=" + args.stage + "; symbols=EURUSD,USDJPY; max_planned_cash_risk=10")


if __name__ == "__main__":
    main()
