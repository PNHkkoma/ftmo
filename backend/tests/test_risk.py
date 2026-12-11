from datetime import datetime, timedelta, timezone

from app.config import Settings
from app.domain.schemas import AccountSnapshot
from app.risk.ftmo_guardian import evaluate_guardian
from app.risk.sizing import calculate_lot


def account(**changes):
    values = {"login": "demo", "is_demo": True, "balance": 100_000, "equity": 100_000, "initial_balance": 100_000}
    values.update(changes)
    return AccountSnapshot(**values)


def test_non_demo_is_always_rejected():
    result = evaluate_guardian(account(is_demo=False), Settings())
    assert not result.allowed
    assert result.reason_codes == ["NON_DEMO_ACCOUNT"]


def test_internal_daily_stop_vetoes():
    result = evaluate_guardian(account(realized_pnl_today=-750), Settings())
    assert not result.allowed
    assert result.reason_codes == ["DAILY_RISK_LOCK"]


def test_losing_streak_unlocks_after_cooldown():
    result = evaluate_guardian(
        account(
            consecutive_losses=3,
            last_loss_at=datetime.now(timezone.utc) - timedelta(hours=25),
        ),
        Settings(),
    )
    assert result.allowed


def test_sizing_rounds_down_to_broker_step():
    lot = calculate_lot(
        equity=100_000,
        risk_pct=0.25,
        stop_distance=0.00123,
        tick_size=0.00001,
        tick_value=1,
        volume_min=0.01,
        volume_max=100,
        volume_step=0.01,
    )
    assert lot == 2.03
