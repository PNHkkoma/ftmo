"""Read-only operator console. Its credential cannot authorize bot/admin endpoints."""

import csv
import hashlib
import json
import math
import secrets
import time
from collections import Counter, deque
from datetime import datetime, timedelta, timezone
from pathlib import Path
from threading import Lock
from urllib.parse import urlsplit

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.api.market_data import current_demo_heartbeat
from app.api.operations import notices_view
from app.api.readiness import readiness
from app.config import get_settings
from app.db.models import ExecutionReconciliation, MarketBar, Order, Signal, TelemetrySample
from app.db.session import get_db
from app.domain.instruments import get_instrument
from app.domain.news_calendar import event_interval
from app.domain.schemas import Bar
from app.ml.features import build_features
from app.risk.session_guard import session_context
from app.services.execution_lease import reservation_details
from app.services.journal import account_hash
from app.services.shadow_observation import shadow_observations
from app.strategy.entry_v2 import entry_aligned
from app.strategy.regime_v2 import classify
from app.strategy.setup_v2 import setup_direction

router = APIRouter(prefix="/ui", tags=["Read-only console"])
ASSETS = Path(__file__).resolve().parents[1] / "static" / "console"
_sessions: dict[str, float] = {}
_attempts: deque = deque(maxlen=100)
_lock = Lock()
COOKIE = "ftmo_observer"
CSP = ("default-src 'self'; script-src 'self'; style-src 'self'; connect-src 'self'; "
       "img-src 'self' data:; object-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'")


def security_headers(response: Response):
    response.headers.update({"Cache-Control": "no-store", "Content-Security-Policy": CSP,
                             "X-Content-Type-Options": "nosniff", "Referrer-Policy": "no-referrer"})


def same_origin(request: Request):
    origin = request.headers.get("origin")
    if origin and (urlsplit(origin).scheme, urlsplit(origin).netloc) != (request.url.scheme, request.url.netloc):
        raise HTTPException(403, "CROSS_ORIGIN_DENIED")


def viewer(request: Request, response: Response):
    security_headers(response)
    token = request.cookies.get(COOKIE, "")
    digest = hashlib.sha256(token.encode()).hexdigest()
    with _lock:
        valid = _sessions.get(digest, 0) > time.monotonic()
    if not valid or not get_settings().dashboard_view_secret:
        raise HTTPException(401, "VIEWER_LOGIN_REQUIRED")


class Login(BaseModel):
    secret: str = Field(min_length=1, max_length=256)


@router.post("/session")
def login(value: Login, request: Request, response: Response):
    same_origin(request)
    security_headers(response)
    expected = get_settings().dashboard_view_secret
    if not expected:
        raise HTTPException(503, "VIEWER_NOT_CONFIGURED")
    now = time.monotonic()
    with _lock:
        # Single private console: a global limit also bounds memory under forwarded traffic.
        while _attempts and _attempts[0] < now - 300:
            _attempts.popleft()
        if len(_attempts) >= 10:
            raise HTTPException(429, "TOO_MANY_LOGIN_ATTEMPTS")
        _attempts.append(now)
    if not secrets.compare_digest(value.secret, expected):
        raise HTTPException(401, "INVALID_VIEWER_SECRET")
    token = secrets.token_urlsafe(48)
    with _lock:
        for digest, expires in list(_sessions.items()):
            if expires <= now:
                del _sessions[digest]
        if len(_sessions) >= 32:
            del _sessions[next(iter(_sessions))]
        _sessions[hashlib.sha256(token.encode()).hexdigest()] = now + 8 * 3600
    response.set_cookie(COOKIE, token, max_age=8 * 3600, httponly=True,
                        secure=request.url.scheme == "https", samesite="strict", path="/ui")
    return {"read_only": True, "expires_in_seconds": 8 * 3600}


@router.delete("/session")
def logout(request: Request, response: Response):
    same_origin(request)
    with _lock:
        _sessions.pop(hashlib.sha256(request.cookies.get(COOKIE, "").encode()).hexdigest(), None)
    response.delete_cookie(COOKIE, path="/ui")
    security_headers(response)
    return {"logged_out": True}


@router.get("/")
def page():
    response = FileResponse(ASSETS / "index.html")
    security_headers(response)
    return response


@router.get("/assets/{name}")
def asset(name: str):
    if name not in {"console.css", "console.js"}:
        raise HTTPException(404)
    response = FileResponse(ASSETS / name)
    security_headers(response)
    return response


def aware(value: datetime) -> datetime:
    return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value.astimezone(timezone.utc)


def safe_numbers(value):
    if isinstance(value, dict):
        return {key: safe_numbers(item) for key, item in value.items()}
    if isinstance(value, list):
        return [safe_numbers(item) for item in value]
    if isinstance(value, float) and not math.isfinite(value):
        return None
    return value


_shadow_cache = None
_shadow_lock = Lock()


def pullback_panel(settings, db, identity, now, scans):
    """Only the current account's last 24 hours of observed setups are shown."""
    global _shadow_cache
    enabled = settings.shadow_pullback_active
    forward = None
    if enabled and identity:
        with _shadow_lock:
            if _shadow_cache is None or _shadow_cache[0] != identity or time.monotonic() >= _shadow_cache[1]:
                forward = shadow_observations(db, identity, now, settings)
                _shadow_cache = (identity, time.monotonic() + 30, forward)
            else:
                forward = _shadow_cache[2]
    latest = {}
    if enabled or settings.demo_pullback_enabled:
        for signal in scans:
            reason = (signal.response or {}).get("shadow_rule_reason")
            if settings.demo_pullback_enabled:
                if signal.execution_mode != "DEMO_AUTO":
                    continue
                reason = (signal.reason_codes or ["WAITING"])[0]
            if reason and signal.symbol not in latest:
                latest[signal.symbol] = {"reason": reason, "at": aware(signal.timestamp).isoformat()}
    report = None
    path = settings.dashboard_reports_path / "pullback-replay.json"
    try:
        if path.stat().st_size <= 2_000_000:
            raw = json.loads(path.read_text(encoding="utf-8"))
            if raw.get("strategy") == "m15-pullback-reclaim-v1" and isinstance(raw.get("dashboard"), dict):
                report = dict(raw["dashboard"])
                report["spread_coverage"] = {
                    symbol: value["common_window_spreads"]["positive_within_cap_fraction"]
                    for symbol, value in raw.get("symbols", {}).items()
                    if symbol in settings.symbol_allowlist and isinstance(value.get("common_window_spreads"), dict)
                    and "positive_within_cap_fraction" in value["common_window_spreads"]
                }
    except (OSError, ValueError, AttributeError):
        pass
    return {"enabled": enabled, "demo_auto": settings.demo_pullback_enabled, "forward": forward, "history": report, "latest_scans": latest}


def training_report(settings):
    path = settings.dashboard_reports_path / "auto_train/status.json"
    try:
        if path.stat().st_size > 5_000_000:
            raise ValueError("oversized report")
        raw = json.loads(path.read_text(encoding="utf-8"))
        allowed = ("state", "model_id", "candidate_rows", "metrics", "eligibility", "updated_at_utc",
                   "checked_at_utc", "source_quality", "reason", "error_type")
        return {"completed_at_utc": raw.get("completed_at_utc"), "symbols": {
            symbol: {key: item[key] for key in allowed if key in item}
            for symbol, item in raw["symbols"].items() if symbol in settings.symbol_allowlist
        }}
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return {"symbols": {}, "error": "TRAINING_REPORT_UNAVAILABLE"}


def market_view(db, settings, symbol, timeframe, observation):
    series = {}
    for tf in ("M15", "H1", "H4"):
        series[tf] = list(reversed(db.scalars(select(MarketBar).where(
            MarketBar.symbol == symbol, MarketBar.timeframe == tf
        ).order_by(desc(MarketBar.open_time_utc)).limit(600)).all()))
    candles = [{"time": aware(bar.open_time_utc).isoformat(), "open": bar.open, "high": bar.high,
                "low": bar.low, "close": bar.close, "volume": bar.tick_volume} for bar in series[timeframe][-120:]]
    quote = next((item for item in observation.get("quotes", []) if item["symbol"] == symbol), None)
    result = {"symbol": symbol, "timeframe": timeframe, "candles": candles, "quote": quote,
              "features": {}, "analysis_as_of": None, "analysis_error": "WAITING_FOR_DATA"}
    if not series["M15"] or quote is None:
        return result
    decision = aware(series["M15"][-1].open_time_utc) + timedelta(minutes=15)
    frames = []
    for tf, minutes in (("M15", 15), ("H1", 60), ("H4", 240)):
        frames.append([Bar(time=aware(bar.open_time_utc), open=bar.open, high=bar.high, low=bar.low,
                           close=bar.close, tick_volume=bar.tick_volume) for bar in series[tf]
                       if aware(bar.open_time_utc) + timedelta(minutes=minutes) <= decision])
    instrument = get_instrument(symbol)
    spread = (quote["ask"] - quote["bid"]) / instrument.pip_size
    try:
        vector = build_features(*frames, decision, spread, pip_size=instrument.pip_size)
        regime = classify(vector.values, settings.min_atr_percentile, settings.max_atr_percentile)
        direction = setup_direction(regime, vector.values)
        result.update(features=vector.values, analysis_as_of=decision.isoformat(), analysis_error=None,
                      regime=regime.value, setup=direction.value,
                      entry_aligned=entry_aligned(direction, vector.values),
                      analysis_note="Latest closed M15 indicators; latest observed spread. Not a trading signal.")
    except (ValueError, KeyError, TypeError) as exc:
        result["analysis_error"] = str(exc)
    return result


@router.get("/data", dependencies=[Depends(viewer)])
def data(symbol: str = "XAUUSD", timeframe: str = Query("M15", pattern="^(M15|H1|H4)$"),
         db: Session = Depends(get_db)):
    settings = get_settings()
    if symbol not in settings.symbol_allowlist:
        raise HTTPException(400, "INVALID_SYMBOL")
    now = datetime.now(timezone.utc)
    login, heartbeat = current_demo_heartbeat(settings, now)
    identity = account_hash(login) if login else None
    samples = db.scalars(select(TelemetrySample).where(TelemetrySample.account_hash == identity)
                        .order_by(desc(TelemetrySample.timestamp)).limit(500)).all()
    observation = heartbeat.get("observation") or {}
    timestamp = datetime.fromisoformat(heartbeat["timestamp_utc"].replace("Z", "+00:00")) if observation else None
    history = observation.get("history_available") is True
    balance, equity = observation.get("balance"), observation.get("equity")
    day_net = None
    if history and all(observation.get(key) is not None for key in (
        "realized_pnl_today", "commissions_today", "swaps_today"
    )):
        day_net = sum(observation[key] for key in (
            "realized_pnl_today", "commissions_today", "swaps_today"
        )) + equity - balance
    policy_keys = ("demo_pullback_waive_counts", "risk_per_trade_pct", "max_open_risk_pct", "internal_daily_stop_pct",
                   "internal_weekly_stop_pct", "internal_total_drawdown_pct", "daily_profit_lock_pct",
                   "max_trades_per_day", "max_trades_per_week", "min_seconds_between_trades",
                   "max_consecutive_losses_day", "max_consecutive_losses_global", "global_loss_cooldown_hours",
                   "label_tp_atr_mult", "label_sl_atr_mult", "max_hold_minutes", "absolute_max_hold_minutes",
                   "min_model_pwin", "min_expected_value_r", "max_model_disagreement")
    signals = db.scalars(select(Signal).where(Signal.account_hash == identity)
                        .order_by(desc(Signal.timestamp)).limit(50)).all()
    funnel_signals = db.scalars(
        select(Signal).where(
            Signal.account_hash == identity,
            Signal.timestamp >= now - timedelta(hours=24),
        ).order_by(desc(Signal.timestamp))
    ).all()
    funnel_by_symbol: dict[str, dict] = {}
    for item in funnel_signals:
        bucket = funnel_by_symbol.setdefault(item.symbol, {
            "symbol": item.symbol, "scanned": 0, "candidates": 0,
            "authorized": 0, "final_entries": 0, "blockers": Counter(),
        })
        bucket["scanned"] += 1
        if item.candidate_direction != "SKIP":
            bucket["candidates"] += 1
        if (item.response or {}).get("execute_allowed") is True:
            bucket["authorized"] += 1
        if item.final_decision in {"BUY", "SELL"}:
            bucket["final_entries"] += 1
        if item.final_decision == "SKIP":
            for code in item.reason_codes or []:
                bucket["blockers"][code] += 1
    decision_funnel = []
    for symbol_name in sorted(funnel_by_symbol):
        bucket = funnel_by_symbol[symbol_name]
        blockers = bucket.pop("blockers")
        bucket["top_blockers"] = [
            {"reason": reason, "count": count}
            for reason, count in blockers.most_common(3)
        ]
        decision_funnel.append(bucket)
    orders = db.execute(select(Order, Signal.symbol, Signal.local_features).join(Signal, Order.signal_id == Signal.id)
                        .where(Signal.account_hash == identity).order_by(desc(Order.opened_at)).limit(100)).all()
    events = []
    calendar_error = None
    try:
        with settings.news_calendar_path.open(encoding="utf-8-sig", newline="") as handle:
            for row in csv.DictReader(handle):
                start, end, uncertain = event_interval(row)
                if end >= now - timedelta(hours=24):
                    events.append({"start": start.isoformat(), "end": end.isoformat(), "all_day": uncertain,
                                   "currency": row["currency"], "name": row.get("name") or row.get("event_name"),
                                   "updated_at": row.get("updated_at")})
        events.sort(key=lambda item: item["start"])
    except (OSError, ValueError, KeyError, TypeError, csv.Error):
        calendar_error = "NEWS_CALENDAR_UNAVAILABLE_OR_INVALID"
    lease = reservation_details(settings, {login} if login else set())
    authorized = next((item for item in signals if (item.response or {}).get("execute_allowed") is True), None)
    authorized_order = db.scalar(select(Order).where(Order.signal_id == authorized.id)) if authorized else None
    authorized_response = authorized.response if authorized else {}
    owner_ids = {item["owner_signal_id"] for item in lease["accounts"]}
    if authorized is None:
        authorized_state = "NO_AUTHORIZED_SIGNAL_RECORDED"
    elif authorized_order is not None:
        authorized_state = f"BROKER_REPORTED_{authorized_order.status}"
    elif authorized.id in owner_ids:
        expires = authorized_response.get("expires_at")
        try:
            expired = expires is None or datetime.fromisoformat(expires.replace("Z", "+00:00")) <= now
        except (AttributeError, ValueError):
            expired = True
        authorized_state = "EXPIRED_WITHOUT_EA_REPORT" if expired else "WAITING_FOR_EA_OR_BROKER_REPORT"
    elif db.scalar(select(ExecutionReconciliation.id).where(ExecutionReconciliation.signal_id == authorized.id)):
        authorized_state = "MANUALLY_RECONCILED_NO_BROKER_FILL"
    else:
        authorized_state = "LEASE_RELEASED_WITHOUT_BROKER_REPORT"
    execution = {
        "backend_mode": settings.execution_mode,
        "backend_auto_armed": (
            settings.execution_mode.value == "DEMO_AUTO" and settings.demo_only and not settings.live_trading
        ),
        "mt5_terminal_connected": bool(heartbeat),
        "mt5_algo_enabled": observation.get("algo_enabled"),
        "ea_execution_enabled": observation.get("ea_execution_enabled"),
        "lease": lease,
        "last_authorized_signal": None if authorized is None else {
            "signal_id": authorized.id, "time": aware(authorized.timestamp).isoformat(), "symbol": authorized.symbol,
            "side": authorized.final_decision, "expires_at": authorized_response.get("expires_at"),
            "state": authorized_state,
        },
        "decision_funnel_24h": decision_funnel,
        "note": (
            "Authorised does not mean broker-filled. A lease blocks a second request until MT5 reports "
            "CLOSED/REJECTED or an operator reconciles it."
        ),
    }
    return safe_numbers({
        "server_time": now.isoformat(), "read_only": True, "readiness": readiness(db),
        "sessions": session_context(now), "operating_notices": notices_view(db),
        "btc_trial": {"enabled": settings.btc_rule_trial_enabled, "cash_cap": settings.btc_rule_trial_cash_cap,
                      "cost_model_confirmed": settings.btc_trial_cost_model_confirmed,
                      "risk_pct": settings.btc_rule_trial_risk_pct, "strategy": "RULE_ONLY_NOT_ML",
                      "daily_weekly_trade_caps_waived": settings.btc_rule_trial_enabled},
        "rule_trials": [
            {"symbol": "BTCUSD", "enabled": settings.btc_rule_trial_enabled,
             "cash_cap": settings.btc_rule_trial_cash_cap,
             "cost_model_confirmed": settings.btc_trial_cost_model_confirmed,
             "risk_pct": settings.btc_rule_trial_risk_pct,
             "strategy": "btc-rule-trial-v1", "daily_weekly_trade_caps_waived": True},
            {"symbol": "XAUUSD", "enabled": settings.xau_rule_trial_enabled,
             "cash_cap": settings.xau_rule_trial_cash_cap,
             "cost_model_confirmed": settings.xau_trial_cost_model_confirmed,
             "risk_pct": settings.xau_rule_trial_risk_pct,
             "strategy": "xau-rule-trial-v1", "daily_weekly_trade_caps_waived": False},
            {"symbol": "EURUSD", "enabled": settings.fx_rule_trial_enabled,
             "cash_cap": settings.fx_rule_trial_cash_cap,
             "cost_reserve_confirmed": settings.fx_trial_cost_reserve_confirmed,
             "risk_pct": settings.fx_rule_trial_risk_pct,
             "strategy": "fx-rule-trial-v1", "daily_weekly_trade_caps_waived": False},
            {"symbol": "USDJPY", "enabled": settings.fx_rule_trial_enabled,
             "cash_cap": settings.fx_rule_trial_cash_cap,
             "cost_reserve_confirmed": settings.fx_trial_cost_reserve_confirmed,
             "risk_pct": settings.fx_rule_trial_risk_pct,
             "strategy": "fx-rule-trial-v1", "daily_weekly_trade_caps_waived": False},
        ],
        "observed_account": ("••••" + (login[-4:] if len(login) > 4 else "")) if login else None,
        "observation": observation, "observation_at": timestamp.isoformat() if timestamp else None,
        "observation_age_seconds": (now - timestamp).total_seconds() if timestamp else None,
        "equity_history": [{"time": aware(item.timestamp).isoformat(),
                            "equity": (item.payload.get("observation") or {}).get("equity")}
                           for item in reversed(samples)],
        # The EA's InitialBalance is a preset. A heartbeat does not verify the FTMO product or its limits.
        "risk": {"initial_balance": None, "day_net": day_net, "ftmo_daily_floor_estimate": None,
                 "ftmo_daily_room_estimate": None, "ftmo_total_floor": None, "ftmo_total_room": None,
                 "policy": {key: getattr(settings, key) for key in policy_keys},
                 "reset_timezone": "Europe/Prague", "profile": None,
                 "warning": "Verify the starting capital, account type and loss limits in FTMO Account MetriX."},
        "market": market_view(db, settings, symbol, timeframe, observation),
        "pullback": pullback_panel(settings, db, identity, now, funnel_signals),
        "training": training_report(settings), "news": events[:40], "calendar_error": calendar_error,
        "execution": execution,
        "signals": [{"time": aware(item.timestamp).isoformat(), "symbol": item.symbol,
                     "decision": item.final_decision, "candidate": item.candidate_direction,
                     "reasons": item.reason_codes, "model_id": item.model_id, "ev": item.expected_value_r}
                    for item in signals],
        "orders": [{"symbol": market, "status": item.status, "side": item.side, "volume": item.volume,
                    "entry": item.entry, "sl": item.sl, "tp": item.tp, "pnl": item.pnl,
                    "commission": item.commission,
                    "net_pnl": item.pnl + item.commission if item.pnl is not None else None,
                    "opened_at": aware(item.opened_at).isoformat(),
                    "closed_at": aware(item.closed_at).isoformat() if item.closed_at else None,
                    "close_reason": item.close_reason,
                    "spread_pips": (features or {}).get("spread_pips"),
                    "sessions": [s["name"] for s in session_context(aware(item.opened_at))
                                 if s["active"] and s["name"] != "Sydney"]}
                   for item, market, features in orders],
        "limitations": ["DEMO_EXECUTION_NOT_VALIDATED", "EXCLUSIVE_EA_REQUEST_BUDGET_SCOPE",
                        "MANUAL_MAINTENANCE_REVIEW_REQUIRED", "CASH_ADJUSTMENTS_REQUIRE_RECONCILIATION",
                        "NO_PROFITABILITY_EVIDENCE", "NO_TICK_BY_TICK_ONLINE_LEARNING"],
    })
