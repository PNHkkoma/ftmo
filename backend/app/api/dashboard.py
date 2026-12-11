from datetime import datetime, timezone

from fastapi import APIRouter, Depends
from sqlalchemy import desc, func, select
from sqlalchemy.orm import Session

from app.api.dependencies import authenticate
from app.api.market_data import current_demo_heartbeat
from app.config import get_settings
from app.db.models import Order, RiskLock, Signal
from app.db.session import get_db
from app.domain.instruments import get_instrument
from app.ml.registry import load_champion
from app.services.journal import account_hash
from app.services.runtime_guard import active_risk_locks
from app.strategy.regime_v2 import classify

router = APIRouter(prefix="/v1", dependencies=[Depends(authenticate)])


@router.get("/dashboard")
def dashboard(db: Session = Depends(get_db)) -> dict:
    settings = get_settings()
    now = datetime.now(timezone.utc)
    login, heartbeat = current_demo_heartbeat(settings, now)
    last_signal = last_order = None
    signal_count = order_count = 0
    if login is not None:
        identity = Signal.account_hash == account_hash(login)
        signal_count = db.scalar(select(func.count()).select_from(Signal).where(identity))
        order_count = db.scalar(select(func.count()).select_from(Order).join(Signal).where(identity))
        last_signal = db.scalar(select(Signal).where(identity).order_by(desc(Signal.timestamp)).limit(1))
        last_order = db.scalar(select(Order).join(Signal).where(identity).order_by(desc(Order.opened_at)).limit(1))
    active_locks = db.scalars(
        select(RiskLock).where(active_risk_locks(settings, now))
    ).all()
    features = last_signal.local_features if last_signal else {}
    response = last_signal.response if last_signal else {}
    account = heartbeat.get("observation") or {}
    daily_net = None
    day_items = ("realized_pnl_today", "commissions_today", "swaps_today")
    if account.get("history_available") and all(account.get(key) is not None for key in day_items):
        daily_net = sum(account[key] for key in day_items) + account["equity"] - account["balance"]
    reported_position = bool(account.get("positions_count"))
    # The terminal's position ticket may change, so historical order risk
    # cannot be assigned to the current holding without a positive match.
    matched_position = last_order and last_order.status == "FILLED" and any(
        str(position["ticket"]) == last_order.mt5_position_id for position in account.get("positions", [])
    )
    regime = None
    if features and {"m15_atr_percentile", "h4_ema20_50_atr", "h4_ema50_200_atr"} <= set(features):
        regime = classify(features).value
    try:
        champion = load_champion(settings.model_registry_path, symbol=settings.symbol)
        model_status = {"champion_id": champion.model_id, "age_days": (now - champion.created_at).days, "health": "OK"}
    except (FileNotFoundError, ValueError, KeyError) as exc:
        model_status = {"champion_id": None, "age_days": None, "health": type(exc).__name__}
    return {
        "signal_count": signal_count,
        "order_count": order_count,
        "last_signal": last_signal.response if last_signal else None,
        "last_execution": last_order.status if last_order else None,
        "risk_locks": [lock.type for lock in active_locks],
        "account": {
            "balance": account.get("balance"),
            "equity": account.get("equity"),
            "currency": account.get("currency"),
            "day_pnl": daily_net,
            "week_pnl": account.get("realized_pnl_week"),
            # MT5 reports neither verified starting capital nor the FTMO product.
            "total_drawdown_pct": None,
            "internal_daily_room_pct": None,
            "ftmo_daily_room_pct": None,
            "position": "FILLED" if reported_position else None,
            "open_risk": last_order.risk_amount if matched_position else None,
        },
        "strategy": {
            "version": last_signal.strategy_version if last_signal else None,
            "h4_regime": regime,
            "latest_candidate": last_signal.candidate_direction if last_signal else None,
            "spread_pips": features.get("spread_pips"),
            "atr_percentile": features.get("m15_atr_percentile"),
            "hour_utc": features.get("hour_utc"),
        },
        "ml": {
            **model_status,
            "p_win": (response.get("model") or {}).get("p_win"),
            "challenger_p_win": (response.get("model") or {}).get("challenger_p_win"),
            "expected_value_r": response.get("expected_value_r"),
            "disagreement": abs(
                (response.get("model") or {}).get("p_win", 0) - (response.get("model") or {}).get("challenger_p_win", 0)
            )
            if (response.get("model") or {}).get("challenger_p_win") is not None
            else None,
            "drift_health": "NOT_EVALUATED",
        },
        "execution": {
            "mode": settings.execution_mode,
            "ea_heartbeats": {login: heartbeat} if login is not None else {},
            "backend_heartbeat": now.isoformat(),
            "current_locks": [lock.type for lock in active_locks],
            "trades_today": account.get("trades_today"),
            "trades_week": account.get("trades_week"),
            "consecutive_losses": account.get("consecutive_losses"),
        },
        "symbols": sorted(settings.symbol_allowlist),
        "instrument_conventions": {
            symbol: {
                "pip_size": get_instrument(symbol).pip_size,
                "max_spread_pips": get_instrument(symbol).max_spread_pips,
            }
            for symbol in sorted(settings.symbol_allowlist)
        },
    }
