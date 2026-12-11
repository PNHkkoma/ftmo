"""Read-only outcomes for independent pullback signals from sampled executable quotes."""

from bisect import bisect_right
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from math import isfinite

from sqlalchemy import select

from app.db.models import Signal, TelemetrySample

WINDOW_HOURS = 24
# MT5 heartbeats normally arrive every minute. A wider gap leaves the outcome unknown.
MAX_GAP = timedelta(seconds=120)
STRATEGY = "pullback-shadow-v1"


def _utc(value):
    if isinstance(value, str):
        value = datetime.fromisoformat(value.replace("Z", "+00:00"))
        if value.tzinfo is None:
            raise ValueError("Timezone required")
    if not isinstance(value, datetime):
        raise ValueError("Invalid timestamp")
    # SQLite returns naive datetimes for timestamp columns stored in UTC.
    return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value.astimezone(timezone.utc)


def _number(value):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not isfinite(value):
        raise ValueError("Finite number required")
    return float(value)


def _quotes(db, identity, start, end, symbols):
    streams = defaultdict(list)
    times = defaultdict(list)
    statement = select(TelemetrySample.timestamp, TelemetrySample.payload["observation"]["quotes"]).where(
        TelemetrySample.account_hash == identity, TelemetrySample.timestamp > start, TelemetrySample.timestamp <= end,
        TelemetrySample.payload["is_demo"].as_boolean().is_(True),
        TelemetrySample.payload["terminal_connected"].as_boolean().is_(True),
    ).order_by(TelemetrySample.timestamp, TelemetrySample.id)
    for received, items in db.execute(statement):
        received = _utc(received)
        for quote in items or ():
            if not isinstance(quote, dict) or quote.get("symbol") not in symbols or quote.get("session_open") is False:
                continue
            symbol = quote["symbol"]
            try:
                stamp = _utc(quote["timestamp_utc"])
                bid, ask = _number(quote["bid"]), _number(quote["ask"])
            except (KeyError, TypeError, ValueError):
                continue
            if not (start < stamp <= received and received - stamp <= MAX_GAP and 0 < bid <= ask):
                continue
            if times[symbol] and stamp <= times[symbol][-1]:
                continue
            times[symbol].append(stamp)
            streams[symbol].append((stamp, bid, ask))
    return times, streams


def _measure(symbol, signal_at, rule, now, times, quotes):
    result = dict(symbol=symbol, side=rule.get("decision"), signal_at=signal_at.isoformat(),
                  entry=None, stop=None, target=None, status="INCOMPLETE", exit_at=None, exit_price=None,
                  sampled_exit_quote=None, observed_r=None, estimated_net_r=None, reason="INVALID_PLAN")
    try:
        start, expiry = _utc(rule["as_of"]), _utc(rule["expires_at"])
        entry, stop, target = (_number(rule[k]) for k in ("entry_price", "stop_price", "target_price"))
        entry_bid, entry_ask = _number(rule["entry_bid"]), _number(rule["entry_ask"])
    except (KeyError, ValueError, TypeError):
        return result
    side = result["side"]
    if not (0 < entry_bid <= entry_ask and (side == "BUY" and 0 < stop < entry == entry_ask < target
            or side == "SELL" and 0 < target < entry == entry_bid < stop)
            and start <= now and start < expiry and abs(signal_at - start) <= MAX_GAP):
        return result
    result.update(signal_at=start.isoformat(), entry=entry, stop=stop, target=target)
    distance = abs(entry - stop)
    direction = 1 if side == "BUY" else -1
    previous = start
    for i in range(bisect_right(times, start), len(times)):
        stamp, bid, ask = quotes[i]
        if stamp - previous > MAX_GAP:
            result["reason"] = "QUOTE_GAP"
            return result
        previous = stamp
        price = bid if direction == 1 else ask
        sampled_price = price
        if stamp > expiry:
            status = "TIMEOUT"
        elif direction * (price - stop) <= 0:
            status = "STOP"
        elif direction * (price - target) >= 0:
            status, price = "TARGET", target
        elif stamp == expiry:
            status = "TIMEOUT"
        else:
            continue
        # Across the expiry boundary, a favorable jump cannot pay more than the target.
        price = min(price, target) if direction == 1 else max(price, target)
        observed = direction * (price - entry) / distance
        result.update(status=status, reason=None, exit_at=stamp.isoformat(), exit_price=price,
                      sampled_exit_quote=sampled_price, observed_r=observed)
        # Executable entry/exit sides already include the spread. Subtract only frozen nonspread costs.
        try:
            fixed = _number(rule["commission_price"])
            slippage = _number(rule["slippage_price"])
            rate = _number(rule["commission_rate_per_side"])
            if min(fixed, slippage, rate) >= 0:
                result["estimated_net_r"] = observed - (fixed + slippage + rate * (entry + price)) / distance
        except (KeyError, ValueError):
            pass
        return result
    if now - previous > MAX_GAP:
        result["reason"] = "QUOTE_GAP"
    else:
        result.update(status="PENDING", reason=None)
    return result


def shadow_observations(db, identity, now, settings):
    """Score 24h of this account's versioned SHADOW setups independently, using two bounded reads."""
    now = _utc(now)
    window_start = now - timedelta(hours=WINDOW_HOURS)
    counts = dict(setups=0, pending=0, target=0, stop=0, timeout=0, incomplete=0)
    result = dict(window_start=window_start.isoformat(), window_end=now.isoformat(), window_hours=WINDOW_HOURS,
                  max_quote_gap_seconds=int(MAX_GAP.total_seconds()), method="SAMPLED_QUOTES_INDEPENDENT",
                  counts=counts, recent=[])
    if not identity:
        return result
    rule = Signal.response["shadow_rule"]
    statement = select(Signal.symbol, Signal.timestamp, Signal.id, rule).where(
        Signal.account_hash == identity, Signal.execution_mode == "SHADOW",
        # Include boundary retries so a signal first observed outside the window stays outside.
        Signal.timestamp >= window_start - 2 * MAX_GAP, Signal.timestamp <= now,
        rule["strategy"].as_string() == STRATEGY,
        rule["decision"].as_string().in_(("BUY", "SELL")),
    )
    first_by_bar = {}
    for symbol, stamp, signal_id, plan in db.execute(statement):
        stamp = _utc(stamp)
        try:
            observed_at = _utc(plan.get("as_of"))
        except (ValueError, TypeError):
            observed_at = stamp
        if observed_at > now:
            continue
        try:
            close = _utc(plan.get("bar_closed_at"))
        except (ValueError, TypeError):
            # Older records lack the bar stamp. Accepted plans arrive within a minute of a closed M15.
            close = observed_at.replace(minute=observed_at.minute // 15 * 15, second=0, microsecond=0)
        key = (symbol, close)
        rank = (observed_at, stamp, signal_id)
        if key not in first_by_bar or rank < first_by_bar[key][0]:
            first_by_bar[key] = (rank, symbol, plan)
    selected = sorted(item for item in first_by_bar.values() if item[0][0] >= window_start)
    if not selected:
        return result
    first_stamp = min(rank[1] for rank, _, _ in selected)
    times, quotes = _quotes(db, identity, first_stamp - MAX_GAP, now, {symbol for _, symbol, _ in selected})
    for (_, stamp, _), symbol, plan in selected:
        observation = _measure(symbol, stamp, plan, now, times[symbol], quotes[symbol])
        counts["setups"] += 1
        counts[observation["status"].lower()] += 1
        result["recent"].append(observation)
    result["recent"] = result["recent"][-30:][::-1]
    return result
