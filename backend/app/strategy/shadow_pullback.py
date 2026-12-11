"""Forward observations at the first quote of a confirmed M15 setup."""
from datetime import datetime, timedelta, timezone

from app.domain.enums import Decision
from app.domain.instruments import get_instrument
from app.domain.schemas import ShadowPullback
from app.ml.features import WINDOWS
from app.risk.news_guard import news_allowed
from app.strategy.pullback import confirmed_pullback, cost_assumptions, pullback_cost_r


def observe_pullback(request, settings, vector, direction):
    account, market = request.account, request.market
    if not account.is_demo or account.login not in settings.account_allowlist:
        return None, "PULLBACK_ACCOUNT_NOT_ALLOWED"
    if vector.history_lengths is None or any(
        vector.history_lengths.get(timeframe, 0) < minimum for timeframe, minimum in WINDOWS.items()
    ):
        return None, "PULLBACK_HISTORY_INCOMPLETE"
    if not confirmed_pullback(direction, vector.values):
        return None, "PULLBACK_NOT_CONFIRMED"
    close = request.bars_m15[-1].time + timedelta(minutes=15)
    quote_at = market.timestamp_utc
    observed_at = max(datetime.now(timezone.utc), quote_at)
    quote_age = (quote_at - close).total_seconds()
    if quote_age < settings.bar_close_settle_seconds or (observed_at - close).total_seconds() > 60:
        return None, "PULLBACK_ENTRY_WINDOW_CLOSED"
    if market.ask <= market.bid or market.spread_pips <= 0:
        return None, "PULLBACK_SPREAD_MISSING"
    if market.session_open is False:
        return None, "BROKER_SESSION_CLOSED"
    allowed, reason = news_allowed(observed_at, settings, symbol=market.symbol)
    if not allowed:
        return None, reason

    atr = vector.values["m15_atr14"]
    sl, tp = settings.label_sl_atr_mult, settings.label_tp_atr_mult
    cost = pullback_cost_r(market.symbol, direction, vector.values, market.bid, tp, sl)
    if cost >= tp / sl:
        return None, "PULLBACK_TARGET_WITHIN_COST"
    slippage, commission_rate = cost_assumptions(market.symbol)
    sign = 1 if direction == Decision.BUY else -1
    entry = market.ask if direction == Decision.BUY else market.bid
    stop = entry - sign * atr * sl
    target = entry + sign * atr * tp
    if (direction == Decision.BUY and stop >= market.bid) or (direction == Decision.SELL and stop <= market.ask):
        return None, "PULLBACK_STOP_WITHIN_SPREAD"
    if min(stop, target) <= 0:
        return None, "PULLBACK_BARRIERS_INVALID"
    horizon = min(settings.label_max_bars * 15, settings.max_hold_minutes, settings.absolute_max_hold_minutes)
    if horizon <= 0:
        return None, "PULLBACK_HORIZON_INVALID"
    return ShadowPullback(
        decision=direction.value, as_of=observed_at, quote_at=quote_at, bar_closed_at=close,
        expires_at=close + timedelta(minutes=horizon), max_bars=settings.label_max_bars,
        entry_bid=market.bid, entry_ask=market.ask, entry_price=entry,
        stop_price=stop, target_price=target, stop_distance_price=atr * sl, take_profit_distance_price=atr * tp,
        spread_pips=market.spread_pips, estimated_cost_r=cost,
        slippage_price=slippage * get_instrument(market.symbol).pip_size,
        commission_price=0.0, commission_rate_per_side=commission_rate,
    ), "SHADOW_PULLBACK_OBSERVED"
