"""Idempotent demo-only runtime preparation. Run on VPS after backing up .env.

Does not store trading account passwords or enable order execution. Secrets are
generated on the server, never included in the source archive or printed.
"""

import argparse
import os
import secrets
from pathlib import Path

if __package__:
    from .write_mt5_preset import observing_profile, read_env_values
else:  # Executed directly as scripts/prepare_server_runtime.py.
    from write_mt5_preset import observing_profile, read_env_values


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--account", required=True, type=int)
    parser.add_argument("--root", type=Path, default=Path("/opt/ftmo"))
    parser.add_argument("--stage", choices=["FREE_TRIAL", "DEMO"])
    parser.add_argument("--account-type", choices=["STANDARD", "SWING"])
    parser.add_argument("--initial-balance")
    parser.add_argument("--mode", choices=["DRY_RUN", "SHADOW"])
    parser.add_argument("--rotate-api-secrets", action="store_true")
    args = parser.parse_args()
    root = args.root
    env_path = root / ".env"
    with env_path.open("rb") as env_file:
        original = env_file.read()
        original_stat = os.fstat(env_file.fileno())
    lines = original.decode("utf-8-sig").splitlines()
    try:
        current = read_env_values(lines)
    except ValueError as exc:
        parser.error(str(exc))
    login = str(args.account)
    same_login = current.get("ALLOWED_ACCOUNTS") == login
    fields = {
        "FTMO_STAGE": args.stage,
        "FTMO_ACCOUNT_TYPE": args.account_type,
        "FTMO_INITIAL_BALANCE": args.initial_balance,
    }
    if not same_login and any(value is None for value in fields.values()):
        parser.error("A new login requires --stage, --account-type and --initial-balance")
    mode = current.get("EXECUTION_MODE") if same_login else None
    profile = {key: value if value is not None else current.get(key, "") for key, value in fields.items()}
    profile["ALLOWED_ACCOUNTS"] = login
    profile["EXECUTION_MODE"] = args.mode or (mode if mode in {"SHADOW", "DRY_RUN"} else "DRY_RUN")
    try:
        profile = observing_profile(profile)
    except ValueError as exc:
        parser.error(str(exc))
    changes = {
        **profile,
        "DEMO_ONLY": "true",
        "LIVE_TRADING": "false",
        "AUTO_PROMOTION": "false",
        "BTC_RULE_TRIAL_ENABLED": "false",
        "XAU_RULE_TRIAL_ENABLED": "false",
        "FX_RULE_TRIAL_ENABLED": "false",
        "SYMBOL": current.get("SYMBOL") or "EURUSD",
        "SYMBOLS": current.get("SYMBOLS") or "EURUSD,USDJPY,XAUUSD",
        "ML_ENABLED": "true",
        "LLM_FILTER_ENABLED": "false",
        "TRAIN_THREADS": "8",
        "BOT_UID": "1000",
        "BOT_GID": "1000",
        "MT5_HISTORY_DIR": (
            "/home/ftmodeploy/.mt5/drive_c/users/ftmodeploy/AppData/Roaming/"
            "MetaQuotes/Terminal/Common/Files/ftmo_history"
        ),
    }
    if args.rotate_api_secrets:
        for name in ("API_SHARED_SECRET", "ADMIN_SECRET", "TRADE_HMAC_SECRET"):
            changes[name] = secrets.token_urlsafe(48)
    updated = []
    seen = set()
    for line in lines:
        key = line.strip().removeprefix("export ").partition("=")[0].strip()
        if key in changes:
            if key not in seen:
                updated.append(f"{key}={changes[key]}")
                seen.add(key)
        else:
            updated.append(line)
    updated.extend(f"{key}={value}" for key, value in changes.items() if key not in seen)
    temporary = root / ".env.prepared"
    descriptor = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8", newline="\n") as handle:
            handle.write("\n".join(updated) + "\n")
            if hasattr(os, "geteuid") and os.geteuid() == 0:
                handle.flush()
                os.fchmod(handle.fileno(), 0o600)
                os.fchown(handle.fileno(), original_stat.st_uid, original_stat.st_gid)
        if env_path.read_bytes() != original:
            raise SystemExit("Local environment was updated concurrently; retry with the current profile")
        os.replace(temporary, env_path)
    except BaseException:
        temporary.unlink(missing_ok=True)
        raise
    for folder in ("data/mt5-inbox", "data/processed", "reports", "models/XAUUSD", "models/USDJPY", "models/EURUSD"):
        (root / folder).mkdir(parents=True, exist_ok=True)
    print(f"DEMO_RUNTIME_PREPARED: {profile['EXECUTION_MODE']}; account allowlisted; no trading enabled")


if __name__ == "__main__":
    main()
