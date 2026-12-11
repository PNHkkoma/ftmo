from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from uuid import uuid4

import pytest
from fastapi import Response

from app.api import signal
from app.domain.enums import Decision, ExecutionMode
from app.domain.schemas import SignalResponse
from app.risk.engine import RiskResult
from app.services.journal import account_hash


@pytest.mark.parametrize(
    ("blocker", "reason"),
    [
        ("session_allowed", "FRIDAY_CUTOFF"),
        ("news_allowed", "HIGH_IMPACT_NEWS"),
        ("risk", "SIGNED_RISK_EXCEEDS_CURRENT_LIMIT"),
        ("none", None),
    ],
)
def test_cached_instruction_respects_current_market_and_risk(monkeypatch, blocker, reason):
    cached = SignalResponse(
        signal_id=uuid4(), decision=Decision.BUY, risk_pct=0.2, reason_codes=["OK"],
        expires_at=datetime.now(timezone.utc) + timedelta(seconds=40),
        trade_signature="signed", execute_allowed=True, execution_mode=ExecutionMode.DEMO_AUTO,
    )
    existing = SimpleNamespace(account_hash=account_hash("demo"), symbol="EURUSD", response=cached.model_dump())
    payload = SimpleNamespace(account=SimpleNamespace(login="demo"), market=SimpleNamespace(symbol="EURUSD"))
    settings = SimpleNamespace(execution_mode=ExecutionMode.DEMO_AUTO, demo_pullback_enabled=False,
                               rule_trial_enabled_for=lambda _: False)
    for gate in ("session_allowed", "news_allowed", "runtime_allowed", "operating_allowed", "entry_window_allowed"):
        monkeypatch.setattr(signal, gate, lambda *args, gate=gate: (gate != blocker, reason))
    monkeypatch.setattr(signal, "evaluate_risk", lambda *_: RiskResult(True, ["OK"], 0.1 if blocker == "risk" else 0.2))
    monkeypatch.setattr(signal, "owns_execution", lambda *_: True)

    http = Response()
    result = signal.replay_signal(existing, payload, settings, None, http)
    assert result.signal_id == cached.signal_id
    if reason:
        assert result.reason_codes == [reason]
        assert result.decision == Decision.SKIP
        assert not result.execute_allowed and result.trade_signature is None
        assert "X-Trade-Signature" not in http.headers
    else:
        assert result == cached
        assert http.headers["X-Trade-Signature"] == cached.trade_signature
