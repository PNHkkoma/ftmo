"""Exercise the deployed read-only console; never log the viewer credential."""

import argparse
import json
from pathlib import Path

from playwright.sync_api import expect, sync_playwright


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", default="http://127.0.0.1:18081")
    parser.add_argument("--key-file", required=True)
    parser.add_argument("--btc-trial", action="store_true")
    parser.add_argument("--expect-paused", action="store_true")
    parser.add_argument("--expect-mode", choices=["DRY_RUN", "SHADOW", "DEMO_AUTO"], default="DRY_RUN")
    args = parser.parse_args()
    failures = []
    reports = Path(__file__).resolve().parents[1] / "reports"
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel="msedge", headless=True)
        page = browser.new_page(viewport={"width": 1440, "height": 1000}, device_scale_factor=1)
        page.on("pageerror", lambda error: failures.append(str(error)))
        page.on("console", lambda message: failures.append(message.text)
                if message.type == "error" and "401" not in message.text and "favicon" not in message.text else None)
        page.goto(args.url + "/ui/")
        page.locator("#viewerSecret").fill(Path(args.key_file).read_text(encoding="utf-8").strip())
        page.locator("#loginForm button").click()
        page.locator("#app").wait_for(state="visible")
        if args.btc_trial:
            with page.expect_response(lambda r: "symbol=BTCUSD" in r.url and r.status == 200):
                page.locator('[data-symbol="BTCUSD"]').click()
            expect(page.locator("#refresh")).to_be_enabled()
        payload = page.evaluate("fetch('/ui/data?symbol=" + ("BTCUSD" if args.btc_trial else "XAUUSD")
                                + "').then(r => r.json())")
        assert payload["read_only"] is True
        assert payload["readiness"]["execution_mode"] == args.expect_mode
        observation = payload["observation"]
        if observation:
            assert payload["observation_at"] and observation["currency"]
            if args.expect_mode in {"DRY_RUN", "SHADOW"}:
                assert observation["ea_execution_enabled"] is False
        else:
            assert payload["observation_at"] is None
            assert payload["market"]["quote"] is None
        assert payload["risk"]["ftmo_daily_room_estimate"] is None
        if args.btc_trial:
            assert payload["btc_trial"]["enabled"]
            assert len(payload["sessions"]) == 4
            assert payload["btc_trial"]["cash_cap"] == 10
        if args.expect_paused:
            assert not payload["readiness"]["auto_entry_ready"]
        market = payload["market"]
        bars = payload["readiness"]["symbols"][market["symbol"]]["bars"]
        minimum_bars = {"M15": 120, "H1": 100, "H4": 200}
        if market["quote"] and all(bars[tf]["count"] >= count for tf, count in minimum_bars.items()):
            assert len(market["candles"]) == 120
            assert market["analysis_error"] is None, market["analysis_error"]
        elif market["quote"] is None:
            assert market["analysis_error"] == "WAITING_FOR_DATA"
        (reports / ("btc-verified-snapshot.json" if args.btc_trial else "observer-verified-snapshot.json")).write_text(
            json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        screenshot = reports / ("btc-desktop.png" if args.btc_trial else "observer-desktop.png")
        page.screenshot(path=str(screenshot), full_page=True)
        symbols = ["USDJPY", "EURUSD", "XAUUSD"] + (["BTCUSD"] if args.btc_trial else [])
        for symbol in symbols:
            with page.expect_response(lambda response: "/ui/data?" in response.url and response.status == 200):
                page.locator(f'[data-symbol="{symbol}"]').click()
            expect(page.locator("#refresh")).to_be_enabled()
        for frame in ("H1", "H4", "M15"):
            with page.expect_response(lambda response: "/ui/data?" in response.url and response.status == 200):
                page.locator(f'[data-frame="{frame}"]').click()
            expect(page.locator("#refresh")).to_be_enabled()
        page.locator("#zone").click()
        assert page.locator("#zone").inner_text() == "VN +7"
        for tab in ("orders", "positions", "signals"):
            page.locator(f'[data-tab="{tab}"]').click()
        page.set_viewport_size({"width": 390, "height": 844})
        page.locator("#overview").scroll_into_view_if_needed()
        assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth"), "Mobile overflow"
        page.screenshot(path=str(reports / "observer-mobile.png"), full_page=True)
        page.locator("#logoutTop").click()
        page.locator("#login").wait_for(state="visible")
        assert page.evaluate("fetch('/ui/data').then(r => r.status)") == 401
        assert not failures, failures
        browser.close()
    print(json.dumps({"browser_checks": "passed", "balance": observation.get("balance"),
                      "mode": args.expect_mode,
                      "candles": len(market["candles"]), "symbols_tested": len(symbols), "timeframes_tested": 3,
                      "mobile_width": 390, "javascript_errors": failures}))


if __name__ == "__main__":
    main()
