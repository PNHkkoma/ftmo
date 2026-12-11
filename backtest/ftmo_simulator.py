from dataclasses import asdict, dataclass
from zoneinfo import ZoneInfo

import pandas as pd

PRAGUE = ZoneInfo("Europe/Prague")


@dataclass
class LimitReport:
    attempted_trades: int = 0
    executed_trades: int = 0
    ftmo_breach_count: int = 0
    internal_lock_count: int = 0
    daily_lock_count: int = 0
    weekly_lock_count: int = 0
    total_lock_count: int = 0
    profit_lock_count: int = 0
    final_balance: float = 0.0
    max_drawdown_pct: float = 0.0

    def as_dict(self) -> dict:
        return asdict(self)


def simulate_limits(
    trades: pd.DataFrame,
    initial_balance: float = 100_000.0,
    risk_pct: float = 0.20,
) -> LimitReport:
    """Replay completed trades chronologically; never reorders or samples events."""
    report = LimitReport(attempted_trades=len(trades), final_balance=initial_balance)
    balance = peak = initial_balance
    day_key = week_key = None
    day_start = week_start = initial_balance
    for row in trades.sort_values("exit_time").itertuples():
        timestamp = pd.Timestamp(row.exit_time)
        timestamp = (
            timestamp.tz_localize("UTC")
            if timestamp.tzinfo is None
            else timestamp.tz_convert("UTC")
        )
        local = timestamp.tz_convert(PRAGUE)
        current_day = local.date()
        current_week = (local.isocalendar().year, local.isocalendar().week)
        if current_day != day_key:
            day_key, day_start = current_day, balance
        if current_week != week_key:
            week_key, week_start = current_week, balance

        daily_loss_pct = max(0.0, (day_start - balance) / initial_balance * 100)
        weekly_loss_pct = max(0.0, (week_start - balance) / initial_balance * 100)
        total_loss_pct = max(0.0, (initial_balance - balance) / initial_balance * 100)
        daily_profit_pct = max(0.0, (balance - day_start) / initial_balance * 100)
        internal_reason = None
        if daily_loss_pct >= 0.60:
            internal_reason = "daily"
            report.daily_lock_count += 1
        elif weekly_loss_pct >= 1.25:
            internal_reason = "weekly"
            report.weekly_lock_count += 1
        elif total_loss_pct >= 3.0:
            internal_reason = "total"
            report.total_lock_count += 1
        elif daily_profit_pct >= 0.60:
            internal_reason = "profit"
            report.profit_lock_count += 1
        if internal_reason:
            report.internal_lock_count += 1
            continue

        pnl = float(row.net_r) * balance * risk_pct / 100.0
        balance += pnl
        report.executed_trades += 1
        peak = max(peak, balance)
        report.max_drawdown_pct = max(
            report.max_drawdown_pct, (peak - balance) / peak * 100
        )
        ftmo_daily = (day_start - balance) / initial_balance * 100
        ftmo_total = (initial_balance - balance) / initial_balance * 100
        if ftmo_daily >= 5.0 or ftmo_total >= 10.0:
            report.ftmo_breach_count += 1
    report.final_balance = balance
    return report
