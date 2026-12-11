import argparse
import json
from dataclasses import asdict, dataclass
from pathlib import Path

import numpy as np
import pandas as pd
from ftmo_simulator import simulate_limits


@dataclass
class Metrics:
    trades: int
    win_rate: float
    avg_win_r: float
    avg_loss_r: float
    expectancy_r: float
    profit_factor: float
    max_drawdown_r: float
    longest_losing_streak: int
    sharpe: float
    sortino: float
    profitable_months_pct: float
    ftmo_breach: bool


def metrics(trades: pd.DataFrame) -> Metrics:
    if trades.empty:
        return Metrics(0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, False)
    values = trades["net_r"].astype(float)
    wins, losses = values[values > 0], values[values < 0]
    equity = values.cumsum()
    drawdown = equity.cummax() - equity
    streak = longest = 0
    for value in values:
        streak = streak + 1 if value < 0 else 0
        longest = max(longest, streak)
    downside = values[values < 0].std(ddof=0)
    monthly = (
        trades.assign(
            month=pd.to_datetime(trades.exit_time, utc=True).dt.to_period("M")
        )
        .groupby("month")
        .net_r.sum()
    )
    std = values.std(ddof=0)
    return Metrics(
        len(values),
        float((values > 0).mean()),
        float(wins.mean()) if len(wins) else 0,
        float(losses.mean()) if len(losses) else 0,
        float(values.mean()),
        float(wins.sum() / abs(losses.sum())) if losses.sum() else 0,
        float(drawdown.max()),
        longest,
        float(values.mean() / std * np.sqrt(len(values))) if std else 0,
        float(values.mean() / downside * np.sqrt(len(values))) if downside else 0,
        float((monthly > 0).mean() * 100),
        bool((drawdown > 3 / 0.25).any()),
    )


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Cost-aware report generator for completed FTMO trades"
    )
    parser.add_argument(
        "csv",
        nargs="?",
        help="CSV containing exit_time,gross_r,spread_r,commission_r,swap_r,slippage_r",
    )
    parser.add_argument("--output", default="backtest/reports/latest.json")
    args = parser.parse_args()
    if not args.csv:
        parser.print_help()
        return
    trades = pd.read_csv(args.csv)
    costs = (
        trades[["spread_r", "commission_r", "swap_r", "slippage_r"]]
        .fillna(0)
        .sum(axis=1)
    )
    trades["net_r"] = trades["gross_r"] - costs
    report = {
        "metrics": asdict(metrics(trades)),
        "limit_simulation": simulate_limits(trades).as_dict(),
        "costs_included": True,
        "source": args.csv,
    }
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
