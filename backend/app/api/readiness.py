"""Read-only operational evidence, deliberately distinct from /health."""

from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.dependencies import authenticate
from app.api.market_data import heartbeat_state
from app.config import get_settings
from app.db.models import MarketBar, Order, Signal
from app.db.session import get_db
from app.domain.enums import ExecutionMode
from app.domain.instruments import get_instrument
from app.ml.features import TIMEFRAME_DURATION, closed_bar_is_current
from app.ml.registry import load_champion
from app.risk.news_guard import news_allowed
from app.risk.session_guard import session_allowed
from app.services.execution_lease import reservation_count
from app.services.journal import account_hash
from app.services.operating_guard import operating_allowed
from app.services.runtime_guard import runtime_allowed

router = APIRouter(prefix="/v1", dependencies=[Depends(authenticate)])


@router.get("/readiness")
def readiness(db: Session = Depends(get_db)) -> dict:
    settings = get_settings()
    now = datetime.now(timezone.utc)
    blockers = []
    if settings.execution_mode != ExecutionMode.DEMO_AUTO:
        blockers.append("EXECUTION_MODE_NOT_DEMO_AUTO")
    if not settings.ml_enabled:
        blockers.append("ML_DISABLED")
    if not settings.account_allowlist:
        blockers.append("ACCOUNT_ALLOWLIST_EMPTY")
    if settings.btc_rule_trial_enabled and not settings.btc_trial_cost_model_confirmed:
        blockers.append("BTC_TRIAL_COST_MODEL_UNCONFIRMED")
    if settings.xau_rule_trial_enabled and not settings.xau_trial_cost_model_confirmed:
        blockers.append("XAU_TRIAL_COST_MODEL_UNCONFIRMED")
    if settings.fx_rule_trial_enabled and not settings.fx_trial_cost_reserve_confirmed:
        blockers.append("FX_TRIAL_COST_RESERVE_UNCONFIRMED")
    allowed, reason = runtime_allowed(db, settings)
    if not allowed:
        blockers.append(reason)
    counts = {
        (row[0], row[1]): {"count": row[2], "latest_bar_utc": row[3]}
        for row in db.execute(
            select(MarketBar.symbol, MarketBar.timeframe, func.count(), func.max(MarketBar.open_time_utc)).group_by(
                MarketBar.symbol, MarketBar.timeframe
            )
        ).all()
    }
    symbols = {}
    for symbol in sorted(settings.symbol_allowlist):
        issues = []
        model_id = None
        model_age_days = None
        try:
            model = load_champion(settings.model_registry_path, symbol=symbol)
            model_id = model.model_id
            model_age_days = (now - model.created_at).total_seconds() / 86400
            if model_age_days < -1 / 24 or model_age_days > settings.max_model_age_days:
                issues.append("MODEL_AGE_INVALID")
            from app.ml.registry import evidence_readiness

            issues.extend(evidence_readiness(settings.model_registry_path, symbol))
        except (OSError, ValueError, KeyError, TypeError):
            issues.append("VALIDATED_CHAMPION_MISSING")
        if settings.demo_pullback_enabled:
            issues = []
            if symbol == "BTCUSD":
                # A historical DST fold can temporarily prevent the EA sending its strict H4 window.
                recent = db.scalar(select(Signal.id).where(Signal.symbol == symbol,
                                   Signal.execution_mode == "DEMO_AUTO",
                                   Signal.account_hash.in_([account_hash(a) for a in settings.account_allowlist]),
                                   Signal.timestamp >= now - timedelta(minutes=20)).limit(1))
                if not recent:
                    issues.append("AWAITING_AUTO_M15_SCAN")
        if settings.has_rule_trial:
            if settings.rule_trial_enabled_for(symbol):
                issues = []  # Rule-only trial; champion information is research, not authorization.
            else:
                issues.append(settings.rule_trial_research_reason())
        ops_ok, ops_reason = operating_allowed(db, settings, symbol, now)
        if not ops_ok:
            issues.append(ops_reason)
        bars = {tf: counts.get((symbol, tf), {"count": 0, "latest_bar_utc": None}) for tf in ("M15", "H1", "H4")}
        if any(bars[tf]["count"] < minimum for tf, minimum in (("M15", 100), ("H1", 100), ("H4", 200))):
            issues.append("MARKET_HISTORY_INSUFFICIENT")
        for timeframe, duration in TIMEFRAME_DURATION.items():
            latest_open = bars[timeframe]["latest_bar_utc"]
            if latest_open is None:
                continue
            # SQLite stores UTC without an offset; PostgreSQL returns aware timestamps.
            if latest_open.tzinfo is None:
                latest_open = latest_open.replace(tzinfo=timezone.utc)
            age = now - (latest_open + duration)
            bars[timeframe]["latest_close_age_seconds"] = int(age.total_seconds())
            if age.total_seconds() < 0:
                issues.append(f"UNCLOSED_OR_FUTURE_{timeframe}_BAR")
            elif not closed_bar_is_current(latest_open, now, timeframe):
                issues.append(f"STALE_{timeframe}_BARS")
        news_ok, news_reason = news_allowed(now, settings, symbol=symbol)
        if not news_ok:
            issues.append(news_reason)
        symbols[symbol] = {
            "pip_size": get_instrument(symbol).pip_size,
            "champion_id": model_id,
            "model_age_days": model_age_days,
            "bars": bars,
            "news_status": news_reason,
            "blockers": issues,
        }
    fresh_demo_accounts = []
    heartbeats = heartbeat_state()
    for account, value in heartbeats.items():
        try:
            timestamp = datetime.fromisoformat(value["timestamp_utc"].replace("Z", "+00:00"))
            age = (now - timestamp).total_seconds()
        except (ValueError, KeyError, TypeError):
            continue
        if (
            account in settings.account_allowlist
            and -5 <= age <= settings.max_market_data_age_seconds
            and value.get("is_demo") is True
            and value.get("terminal_connected") is True
            and value.get("execution_mode") == settings.execution_mode.value
        ):
            fresh_demo_accounts.append(account)
            obs = value.get("observation") or {}
            counts_waived = obs.get("trade_counts_waived", False)
            if settings.demo_pullback_enabled and counts_waived != settings.demo_pullback_waive_counts:
                blockers.append("EA_TRADE_COUNT_POLICY_MISMATCH")
            if obs.get("daily_target_reached"):
                blockers.append("DAILY_TARGET_REACHED")
    if not fresh_demo_accounts:
        blockers.append("FRESH_ALLOWLISTED_DEMO_HEARTBEAT_MISSING")
    latest_snapshot = db.scalar(
        select(Signal)
        .where(Signal.account_hash.in_([account_hash(account) for account in settings.account_allowlist]))
        .order_by(Signal.timestamp.desc())
        .limit(1)
    )
    demo_verified = bool(latest_snapshot and latest_snapshot.account_snapshot.get("is_demo") is True)
    if not demo_verified:
        blockers.append("DEMO_ACCOUNT_SNAPSHOT_MISSING")
    if settings.demo_pullback_enabled or settings.btc_rule_trial_enabled:
        quotes = {}
        for account in fresh_demo_accounts:
            hb = heartbeats[account]
            for quote in (hb.get("observation") or {}).get("quotes", []):
                close = quote.get("session_close_utc")
                quotes[quote["symbol"]] = SimpleNamespace(
                    session_open=quote.get("session_open"),
                    session_checked_at=datetime.fromisoformat(hb["timestamp_utc"]),
                    session_close_utc=datetime.fromisoformat(close) if close else None,
                )
        if settings.demo_pullback_enabled:
            session_reason = "NO_SYMBOL_ENTRY_SESSION"
            for name, status in symbols.items():
                allowed, reason = session_allowed(now, settings, name, quotes.get(name))
                if allowed:
                    session_reason = "BROKER_SESSION_OK"
                else:
                    status["blockers"].append(reason)
        else:
            session_ok, session_reason = session_allowed(now, settings, "BTCUSD", quotes.get("BTCUSD"))
            if not session_ok:
                blockers.append(session_reason)
    else:
        session_ok, session_reason = session_allowed(now, settings)
        if not session_ok:
            blockers.append(session_reason)
    open_positions = db.scalar(select(func.count()).select_from(Order).where(Order.status == "FILLED")) or 0
    if open_positions:
        blockers.append("ACCOUNT_POSITION_UNRECONCILED")
    reserved_accounts = None
    if settings.execution_mode == ExecutionMode.DEMO_AUTO:
        reserved_accounts = reservation_count(settings, settings.account_allowlist)
        if reserved_accounts is None:
            blockers.append("REDIS_LOCK_SERVICE_UNAVAILABLE")
        elif reserved_accounts:
            blockers.append("ACCOUNT_EXECUTION_RESERVED")
    return {
        "execution_mode": settings.execution_mode,
        "demo_only": settings.demo_only,
        "live_trading": settings.live_trading,
        "auto_entry_ready": not blockers and any(not value["blockers"] for value in symbols.values()),
        "blockers": blockers,
        "symbols": symbols,
        "fresh_demo_account_count": len(fresh_demo_accounts),
        "demo_account_snapshot_verified": demo_verified,
        "session_status": session_reason,
        "unreconciled_positions": open_positions,
        "reserved_account_count": reserved_accounts,
        "account_wide_risk_cap_pct": settings.max_open_risk_pct,
        "maximum_concurrent_positions": 1,
        "note": "Readiness is operational evidence, not a profitability guarantee; each order still passes all gates.",
    }
