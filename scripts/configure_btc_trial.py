"""VPS-only two-stage configuration; terminal must be stopped. Never prints secrets."""
import argparse
import os
import re
import subprocess
from pathlib import Path


def atomic(path, content, encoding):
    temporary = path.with_name(path.name + ".btc.tmp")
    descriptor = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(descriptor, "w", encoding=encoding, newline="\r\n" if encoding == "utf-16" else "\n") as f:
        f.write(content)
    os.replace(temporary, path)
    if os.name != "nt":
        import pwd

        user = pwd.getpwnam("ftmodeploy")
        os.chown(path, user.pw_uid, user.pw_gid)
        os.chmod(path, 0o600)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--stage", choices=["collect", "demo"], required=True)
    parser.add_argument("--confirm-observed-btc-costs", action="store_true")
    parser.add_argument("--reviewed-entry-lock-recovery", action="store_true")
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
    if values.get("ALLOWED_ACCOUNTS") != "1514532782" or values.get("LIVE_TRADING", "").lower() != "false":
        raise SystemExit("UNEXPECTED_ACCOUNT_OR_LIVE_SETTING")
    mode = "DEMO_AUTO" if args.stage == "demo" else "DRY_RUN"
    changes = {"SYMBOLS": "BTCUSD,XAUUSD,USDJPY,EURUSD", "TRAIN_SYMBOLS": "BTCUSD,XAUUSD,USDJPY,EURUSD",
               "BTC_RULE_TRIAL_ENABLED": "true", "BTC_RULE_TRIAL_RISK_PCT": "0.02",
               "BTC_RULE_TRIAL_CASH_CAP": "10", "EXECUTION_MODE": mode,
               "BTC_TRIAL_COST_MODEL_CONFIRMED": str(args.confirm_observed_btc_costs).lower()}
    rows = [row for row in rows if row.partition("=")[0] not in changes]
    rows.extend(f"{key}={value}" for key, value in changes.items())
    profiles = terminal / "MQL5/Profiles/Charts/FTMO-DEMO"
    matches = [(p, p.read_text(encoding="utf-16")) for p in profiles.glob("*.chr")]
    matches = [(p, text) for p, text in matches if "name=FtmoBridgeEA" in text]
    if len(matches) != 1:
        raise SystemExit("EXPECTED_ONE_MASTER_EA")
    path, text = matches[0]
    inputs = {"InputSymbols": changes["SYMBOLS"], "BtcRuleTrialEnabled": "true", "ExecutionMode": mode,
              "ExecutionEnabled": "true" if args.stage == "demo" else "false", "MaxSpreadPipsBTCUSD": "50.0",
              "ReviewedEntryLockRecovery": str(args.reviewed_entry_lock_recovery).lower()}
    inputs.update(BtcCostModelConfirmed=str(args.confirm_observed_btc_costs).lower(), BtcCommissionRatePerSide="0.0004")
    for key, value in inputs.items():
        pattern = rf"(?m)^{re.escape(key)}=.*$"
        if re.search(pattern, text):
            text = re.sub(pattern, f"{key}={value}", text)
        else:
            text = text.replace("</inputs>", f"{key}={value}\n</inputs>")
    # Common/EA execution switches are activated separately after evidence checks.
    atomic(env_path, "\n".join(rows) + "\n", "utf-8")
    atomic(path, text, "utf-16")
    print(f"BTC_STAGE_CONFIGURED={args.stage}; strategy=rule-only; other symbols research-only")


if __name__ == "__main__":
    main()
