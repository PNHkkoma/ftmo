"""Render a private MT5 Expert-input set from the VPS .env.

It is used only to recover a manually attached FtmoBridgeEA after a chart
profile has been lost.  Secrets are written with mode 0600 and are never
printed.  The EA remains attached by the terminal UI; this script cannot place
an order or start MT5.
"""

import os
from pathlib import Path


def main() -> None:
    root = Path("/opt/ftmo")
    rows = (root / ".env").read_text(encoding="utf-8").splitlines()
    values = dict(row.split("=", 1) for row in rows if "=" in row and not row.startswith("#"))
    if values.get("ALLOWED_ACCOUNTS") != "1514532782" or values.get("LIVE_TRADING", "").lower() != "false":
        raise SystemExit("UNEXPECTED_ACCOUNT_OR_LIVE_SETTING")
    setting = {
        "BackendUrl": "http://127.0.0.1:8000",
        "ApiSharedSecret": values["API_SHARED_SECRET"],
        "TradeHmacSecret": values["TRADE_HMAC_SECRET"],
        "InputSymbols": values.get("SYMBOLS", "BTCUSD,XAUUSD,USDJPY,EURUSD"),
        "DemoOnly": "true",
        "ExecutionEnabled": "true",
        "ExecutionMode": values.get("EXECUTION_MODE", "DEMO_AUTO"),
        "AllowedAccounts": values["ALLOWED_ACCOUNTS"],
        "AccountStage": values.get("FTMO_STAGE", "FREE_TRIAL"),
        "AccountType": values.get("FTMO_ACCOUNT_TYPE", "SWING"),
        "InitialBalance": "50000",
        "BrokerTimeZone": "FTMO_NY_CLOSE",
        "BrokerTimezoneConfirmed": "true",
        "BrokerFixedUtcOffsetMinutes": "0",
        # The EA's executable ceiling is intentionally stricter than the
        # legacy environment field: it must never receive a value above 0.20.
        "HardRiskCapPct": "0.20",
        "LocalDailyStopPct": values.get("INTERNAL_DAILY_STOP_PCT", "0.60"),
        "LocalTotalDrawdownStopPct": values.get("INTERNAL_TOTAL_DRAWDOWN_PCT", "3.00"),
        "MaxSpreadPipsEURUSD": "1.5",
        "MaxSpreadPipsUSDJPY": "2.0",
        "MaxSpreadPipsXAUUSD": "5.0",
        "MaxSpreadPipsBTCUSD": "50.0",
        "BtcRuleTrialEnabled": values.get("BTC_RULE_TRIAL_ENABLED", "false"),
        "BtcCostModelConfirmed": values.get("BTC_TRIAL_COST_MODEL_CONFIRMED", "false"),
        "BtcCommissionRatePerSide": "0.0004",
        "XauRuleTrialEnabled": values.get("XAU_RULE_TRIAL_ENABLED", "false"),
        "XauCostModelConfirmed": values.get("XAU_TRIAL_COST_MODEL_CONFIRMED", "false"),
        "XauCommissionRatePerSideReserve": "0.00005",
        "FxRuleTrialEnabled": values.get("FX_RULE_TRIAL_ENABLED", "false"),
        "FxCostReserveConfirmed": values.get("FX_TRIAL_COST_RESERVE_CONFIRMED", "false"),
        "FxTrialSizingReservePct": "0.25",
        "ReviewedEntryLockRecovery": "false",
        "SignalTtlSeconds": values.get("SIGNAL_TTL_SECONDS", "60"),
        "MaxTickAgeSeconds": values.get("MAX_MARKET_DATA_AGE_SECONDS", "120"),
        "BarCloseSettleSeconds": values.get("BAR_CLOSE_SETTLE_SECONDS", "3"),
        "MaxHoldMinutes": values.get("MAX_HOLD_MINUTES", "480"),
        "AbsoluteMaxHoldMinutes": values.get("ABSOLUTE_MAX_HOLD_MINUTES", "720"),
        "HistoryExportEnabled": "true",
        "HistoryBarsPerTimeframe": "100000",
        "HistoryExportIntervalSeconds": "3600",
        "NewsExportEnabled": "true",
        "NewsExportIntervalSeconds": "3600",
        "MagicNumber": "26082501",
    }
    output = Path("/home/ftmodeploy/.mt5/drive_c/MT5/MQL5/Profiles/Tester/FtmoBridgeEA-demo.set")
    output.parent.mkdir(parents=True, exist_ok=True)
    temporary = output.with_suffix(".set.tmp")
    descriptor = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(descriptor, "w", encoding="utf-8", newline="\r\n") as stream:
        for key, value in setting.items():
            stream.write(f"{key}={value}\n")
    os.replace(temporary, output)
    if os.name != "nt":
        import pwd

        user = pwd.getpwnam("ftmodeploy")
        os.chown(output, user.pw_uid, user.pw_gid)
        os.chmod(output, 0o600)
    print("MT5_DEMO_SET_RENDERED")


if __name__ == "__main__":
    main()
