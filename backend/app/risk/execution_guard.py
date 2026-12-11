"""Post-fill audit: slippage is not bounded by a pre-trade percentage check."""


def filled_risk_breach(report, signal, settings) -> dict | None:
    if report.status != "FILLED" or report.risk_amount is None:
        return None
    account = signal.account_snapshot
    initial = float(account.get("initial_balance") or 0)
    equity = float(account.get("equity") or 0)
    requested_pct = float(signal.response.get("risk_pct") or 0)
    limit_pct = min(requested_pct, settings.max_open_risk_pct, settings.risk_per_trade_pct)
    authorized_cash = min(initial, equity) * limit_pct / 100
    observed_cash = report.risk_amount + max(0, -report.commission)
    if authorized_cash <= 0 or observed_cash > authorized_cash + 0.01:
        return {"authorized_risk_cash": authorized_cash, "observed_risk_cash": observed_cash}
    return None
