from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from uuid import uuid4

from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from app.api import execution
from app.db.models import RiskLock, Signal
from app.db.session import Base
from app.domain.schemas import ExecutionReport


def test_reviewed_old_breach_does_not_disable_new_breach_lock(monkeypatch):
    now = datetime.now(timezone.utc)
    signal_id = uuid4()
    signal = SimpleNamespace(id=str(signal_id), final_decision="BUY", account_hash="lock-rearm-test")
    monkeypatch.setattr(execution, "save_execution", lambda *args: None)
    monkeypatch.setattr(execution, "filled_risk_breach", lambda *args: {"observed_risk_cash": 15})
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        db.add(RiskLock(type="EXECUTION_RISK_BREACH", activated_at=now - timedelta(hours=1),
                        expires_at=now - timedelta(minutes=1), reason="Reviewed previous incident"))
        db.commit()

        class ReportSession:
            def scalar(self, statement):
                if statement.column_descriptions[0]["entity"] is Signal:
                    return signal
                return db.scalar(statement)

            def add(self, value):
                db.add(value)

            def commit(self):
                db.commit()

        report = ExecutionReport(signal_id=signal_id, status="FILLED", position_id="p", order_id="o", deal_id="d",
            side="BUY", volume=.01, fill_price=100, sl=90, tp=110, risk_amount=15, timestamp=now)
        execution.execution_report(report, ReportSession())
        execution.execution_report(report, ReportSession())
        rows = db.scalars(select(RiskLock)).all()
        assert len(rows) == 2
        assert sum(row.expires_at is None for row in rows) == 1
