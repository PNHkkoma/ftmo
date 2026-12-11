from app.config import Settings
from app.domain.enums import AccountStage, ExecutionMode
from app.domain.schemas import AccountSnapshot
from app.risk.ftmo_guardian import evaluate_guardian


def account(stage: AccountStage) -> AccountSnapshot:
    return AccountSnapshot(
        login="123",
        is_demo=True,
        balance=100_000,
        equity=100_000,
        initial_balance=100_000,
        stage=stage,
    )


def test_demo_auto_rejects_paid_stage():
    settings = Settings(execution_mode=ExecutionMode.DEMO_AUTO, allowed_accounts="123")
    assert evaluate_guardian(account(AccountStage.CHALLENGE), settings).reason_codes == ["ACCOUNT_STAGE_MODE_MISMATCH"]


def test_paid_evaluation_accepts_challenge_stage():
    settings = Settings(execution_mode=ExecutionMode.PAID_EVALUATION, allowed_accounts="123", ftmo_stage="CHALLENGE")
    assert evaluate_guardian(account(AccountStage.CHALLENGE), settings).allowed
