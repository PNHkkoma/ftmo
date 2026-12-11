"""Read-only VPS preflight, optional explicit recording of a reviewed FTMO update."""
import argparse
import http.cookiejar
import json
import os
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--record-reviewed-update", help="Date of official update actually checked, YYYY-MM-DD")
    args = parser.parse_args()
    root = Path("/opt/ftmo")
    values = dict(line.split("=", 1) for line in (root / ".env").read_text().splitlines()
                  if "=" in line and not line.startswith("#"))
    if values.get("ALLOWED_ACCOUNTS") != "1514532782" or values.get("LIVE_TRADING", "").lower() != "false":
        raise SystemExit("UNEXPECTED_ACCOUNT_OR_MODE")
    opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))

    def call(path, data=None, admin=False):
        headers = {"Content-Type": "application/json"}
        if admin:
            headers["X-Admin-Secret"] = values["ADMIN_SECRET"]
        req = urllib.request.Request("http://127.0.0.1:8000" + path,
                                     data=json.dumps(data).encode() if data is not None else None, headers=headers)
        with opener.open(req, timeout=15) as response:
            return json.load(response)

    call("/ui/session", {"secret": values["DASHBOARD_VIEW_SECRET"]})
    snapshot = call("/ui/data?symbol=BTCUSD")
    obs = snapshot["observation"]
    assert snapshot["btc_trial"]["enabled"] and snapshot["btc_trial"]["cash_cap"] <= 10
    assert snapshot["btc_trial"].get("cost_model_confirmed"), "BTC_TRIAL_COST_MODEL_UNCONFIRMED"
    assert obs["server"] == "FTMO-Demo" and obs["currency"] == "USD" and obs["initial_balance"] == 50000
    assert obs["positions_count"] == 0 and obs["pending_orders_count"] == 0
    assert snapshot["readiness"]["fresh_demo_account_count"] == 1
    assert snapshot["market"]["analysis_error"] is None
    now = datetime.now(timezone.utc)
    quote = snapshot["market"]["quote"]
    assert 0 <= (now - datetime.fromisoformat(quote["timestamp_utc"].replace("Z", "+00:00"))).total_seconds() <= 120
    assert quote["session_open"]
    assert datetime.fromisoformat(quote["session_close_utc"].replace("Z", "+00:00")) > now + timedelta(hours=2)
    contract_path = Path(values["MT5_HISTORY_DIR"]) / "contracts.json"
    contracts = json.loads(contract_path.read_text())
    assert (now - datetime.fromisoformat(contracts["timestamp_utc"].replace("Z", "+00:00"))).total_seconds() <= 120
    btc = next(item for item in contracts["symbols"] if item["symbol"] == "BTCUSD")
    assert contracts.get("btc_cost_model_confirmed")
    rate = contracts["btc_commission_rate_per_side"]
    assert rate >= .0004
    assert btc["profit_calc_ok"] and btc["volume_min"] > 0 and btc["volume_step"] > 0 and btc["tick_size"] > 0
    spread = quote["ask"] - quote["bid"]
    atr = snapshot["market"]["features"]["m15_atr14"]
    fees_per_lot = 2 * btc["ask"] * btc["contract_size"] * rate
    minimum_lot_risk = (abs(btc["loss_per_lot_100usd_move"]) * atr * .45 / 100 + fees_per_lot) * btc["volume_min"]
    ea_test_lot = btc["risk_test_lot_50usd_sl"]
    assert ea_test_lot >= btc["volume_min"]
    ea_test_risk = ea_test_lot * (abs(btc["loss_per_lot_100usd_move"]) * .5 + fees_per_lot)
    assert ea_test_risk <= 9.0001
    assert spread <= 50 and spread / atr <= .12 and minimum_lot_risk <= 9
    result = {"checked_at": now.isoformat(), "preflight": "PASSED", "mode": values["EXECUTION_MODE"],
              "quote": quote, "atr": atr, "minimum_lot_stop_risk": minimum_lot_risk,
              "account_positions": 0, "cash_cap": 10, "strategy": "BTC_RULE_ONLY"}
    result.update(commission_rate_per_side=rate, ea_sizing_test_lot=ea_test_lot,
                  ea_sizing_test_all_in_risk=ea_test_risk, auto_entry_ready=snapshot["readiness"]["auto_entry_ready"],
                  blockers=snapshot["readiness"]["blockers"])
    if args.record_reviewed_update:
        update = datetime.fromisoformat(args.record_reviewed_update).replace(tzinfo=timezone.utc)
        assert timedelta(0) <= now - update < timedelta(days=7), "review must reference a recent checked update"
        result["review"] = call("/v2/admin/notices", {
            "symbol": "BTCUSD", "action": "REVIEW", "starts_at": now.isoformat(),
            "ends_at": (now + timedelta(hours=23, minutes=55)).isoformat(),
            "note": (f"Checked FTMO update {args.record_reviewed_update}: maintenance is cTrader, not this MT5. "
                     "Crypto unexpected news still requires operator monitoring."),
            "source": "https://ftmo.com/en/trading-updates/",
        }, admin=True)
        result["holiday_block"] = call("/v2/admin/notices", {
            "symbol": "XAUUSD", "action": "BLOCK", "starts_at": "2026-09-07T16:30:00Z",
            "ends_at": "2026-09-08T22:05:00Z",
            "note": ("Conservative Labor Day metal block: FTMO close 7 Sep 21:30 GMT+3 = 18:30 UTC; "
                     "includes 2h buffer and following-day review."),
            "source": "https://ftmo.com/en/trading-updates/",
        }, admin=True)
        target = root / "dashboard-admin-key.txt"
        descriptor = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        os.chmod(target, 0o600)
        with os.fdopen(descriptor, "w") as handle:
            handle.write(values["ADMIN_SECRET"] + "\n")
    (root / "reports/btc-preflight.json").write_text(json.dumps(result, indent=2))
    print(json.dumps(result))


if __name__ == "__main__":
    main()
