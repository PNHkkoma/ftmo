from datetime import datetime, timezone

from app.domain.enums import ExecutionMode
from app.risk.ftmo_time import ftmo_day_start_utc
from app.services.signing import canonical_instruction, sign_instruction, verify_instruction


def test_execution_modes_are_strictly_adjacent():
    assert ExecutionMode.DRY_RUN.next_mode() == ExecutionMode.SHADOW
    assert ExecutionMode.SHADOW.next_mode() != ExecutionMode.PAID_EVALUATION


def test_prague_day_boundary_is_dst_safe():
    winter = ftmo_day_start_utc(datetime(2026, 1, 15, 12, tzinfo=timezone.utc))
    summer = ftmo_day_start_utc(datetime(2026, 7, 15, 12, tzinfo=timezone.utc))
    assert winter.hour == 23
    assert summer.hour == 22


def test_trade_hmac_detects_modification():
    expires = datetime(2026, 8, 25, 12, tzinfo=timezone.utc)
    payload = canonical_instruction("id", "123", "EURUSD", "BUY", 0.2, 0.0007, 0.0009, expires)
    signature = sign_instruction(payload, "s" * 32)
    assert verify_instruction(payload, signature, "s" * 32)
    assert not verify_instruction(payload.replace("BUY", "SELL"), signature, "s" * 32)
