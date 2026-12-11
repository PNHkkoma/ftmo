"""Write a demo-only MT5 observation preset for one configured account."""

import argparse
import math
import os
import re
import tempfile
from decimal import Decimal, InvalidOperation
from pathlib import Path


def read_env_values(lines):
    values = {}
    for line in lines:
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        key, separator, value = line.removeprefix("export ").partition("=")
        if separator:
            value = value.strip()
            if value and value[0] in ("'", '"'):
                quoted = re.fullmatch(r"""(["'])(.*)\1(?:\s+#.*)?""", value)
                if quoted is None:
                    raise ValueError(f"Invalid quoted value for {key.strip()}")
                value = quoted[2]
            else:
                value = re.split(r"\s+#", value, maxsplit=1)[0].rstrip()
            values[key.strip()] = value
    return values


def observing_profile(values):
    profile = {}
    for key, allowed in (
        ("EXECUTION_MODE", {"DRY_RUN", "SHADOW"}),
        ("FTMO_ACCOUNT_TYPE", {"STANDARD", "SWING"}),
        ("FTMO_STAGE", {"FREE_TRIAL", "DEMO"}),
    ):
        value = str(values.get(key, "")).strip().upper()
        if value not in allowed:
            raise ValueError(f"{key} must be one of {', '.join(sorted(allowed))}")
        profile[key] = value
    login = str(values.get("ALLOWED_ACCOUNTS", "")).strip()
    if not re.fullmatch(r"[0-9]+", login):
        raise ValueError("ALLOWED_ACCOUNTS must contain a single positive MT5 login")
    login = login.lstrip("0")
    if not login or len(login) > 19 or int(login) > 2**63 - 1:
        raise ValueError("ALLOWED_ACCOUNTS must contain a single positive MT5 login")
    profile["ALLOWED_ACCOUNTS"] = login
    raw = str(values.get("FTMO_INITIAL_BALANCE", "")).strip()
    error = "FTMO_INITIAL_BALANCE must be a finite, positive MT5 amount"
    if not re.fullmatch(r"[+]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[Ee][+-]?[0-9]+)?", raw):
        raise ValueError(error)
    try:
        balance = Decimal(raw)
        numeric = float(balance)
    except (ValueError, InvalidOperation, OverflowError):
        raise ValueError(error) from None
    if not math.isfinite(numeric) or numeric <= 0:
        raise ValueError(error)
    amount = format(balance, "f")
    profile["FTMO_INITIAL_BALANCE"] = amount.rstrip("0").rstrip(".") if "." in amount else amount
    return profile


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=Path("/opt/ftmo"))
    parser.add_argument("--preset-dir", type=Path, default=Path("/home/ftmodeploy/.mt5/drive_c/MT5/MQL5/Presets"))
    parser.add_argument("--broker-timezone", default="UNCONFIRMED", choices=["UNCONFIRMED", "FTMO_NY_CLOSE"])
    args = parser.parse_args()
    try:
        values = read_env_values((args.root / ".env").read_text(encoding="utf-8-sig").splitlines())
        profile = observing_profile(values)
    except ValueError as exc:
        parser.error(str(exc))
    symbols = [symbol.strip().upper() for symbol in values.get("SYMBOLS", "EURUSD,USDJPY,XAUUSD").split(",")]
    if not set(symbols) <= {"BTCUSD", "EURUSD", "USDJPY", "XAUUSD"} or len(symbols) != len(set(symbols)):
        parser.error("SYMBOLS must contain distinct supported MT5 instruments")
    for key in ("API_SHARED_SECRET", "TRADE_HMAC_SECRET"):
        secret = values.get(key, "")
        if len(secret) < 32 or secret.startswith("CHANGE_ME") or any(char in secret for char in "\r\n\x00"):
            parser.error(f"Invalid {key}")
    config = {
        "BackendUrl": "http://127.0.0.1:8000",
        "ApiSharedSecret": values["API_SHARED_SECRET"],
        "TradeHmacSecret": values["TRADE_HMAC_SECRET"],
        "InputSymbols": ",".join(symbols),
        "DemoOnly": "true",
        "ExecutionEnabled": "false",
        "ExecutionMode": profile["EXECUTION_MODE"],
        "AllowedAccounts": profile["ALLOWED_ACCOUNTS"],
        "AccountStage": profile["FTMO_STAGE"],
        "AccountType": profile["FTMO_ACCOUNT_TYPE"],
        "InitialBalance": profile["FTMO_INITIAL_BALANCE"],
        "BtcRuleTrialEnabled": "false",
        "BtcCostModelConfirmed": "false",
        "XauRuleTrialEnabled": "false",
        "XauCostModelConfirmed": "false",
        "FxRuleTrialEnabled": "false",
        "FxCostReserveConfirmed": "false",
        "ReviewedEntryLockRecovery": "false",
        "BrokerTimeZone": args.broker_timezone,
        "BrokerTimezoneConfirmed": "false" if args.broker_timezone == "UNCONFIRMED" else "true",
        "BrokerFixedUtcOffsetMinutes": "0",
        "HistoryExportEnabled": "true",
        "HistoryBarsPerTimeframe": "100000",
        "HistoryExportIntervalSeconds": "3600",
    }
    folder = args.preset_dir
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / "ftmo-demo.set"
    descriptor, temporary = tempfile.mkstemp(dir=folder, prefix="ftmo-demo.", suffix=".tmp")
    try:
        with os.fdopen(descriptor, "w", encoding="utf-16", newline="\r\n") as handle:
            handle.write("\n".join(f"{key}={value}" for key, value in config.items()) + "\n")
            if hasattr(os, "geteuid") and os.geteuid() == 0:
                handle.flush()
                directory = folder.stat()
                os.fchmod(handle.fileno(), 0o600)
                os.fchown(handle.fileno(), directory.st_uid, directory.st_gid)
        os.replace(temporary, path)
    finally:
        Path(temporary).unlink(missing_ok=True)
    print("MT5_PRESET_WRITTEN")


if __name__ == "__main__":
    main()
