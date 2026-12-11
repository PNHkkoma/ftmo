from datetime import datetime, timezone
from uuid import uuid4

import pytest
from sqlalchemy import select

from app.db.models import Order
from app.db.session import SessionLocal
from app.domain.schemas import ExecutionReport
from app.services.journal import save_execution


def test_close_report_updates_existing_order_and_calculates_r():
    now = datetime.now(timezone.utc)
    with SessionLocal() as db:
        order = Order(
            signal_id="test-signal",
            mt5_position_id="position-journal-test",
            status="FILLED",
            risk_amount=250,
            commission=-2,
            opened_at=now,
        )
        db.add(order)
        db.commit()

        report = ExecutionReport(
            position_id="position-journal-test",
            deal_id="close-deal",
            status="CLOSED",
            commission=-2,
            pnl=104,
            timestamp=now,
        )
        save_execution(db, report)

        saved = db.scalar(select(Order).where(Order.mt5_position_id == "position-journal-test"))
        assert saved.status == "CLOSED"
        assert saved.commission == -4
        assert saved.pnl_r == pytest.approx(0.4)


def test_late_broker_fill_reconciles_failed_attempt_and_both_commissions_once():
    now = datetime.now(timezone.utc)
    signal = uuid4()
    with SessionLocal() as db:
        save_execution(db, ExecutionReport(signal_id=signal, status="FAILED", order_id="late-order", timestamp=now))
        filled = ExecutionReport(signal_id=signal, order_id="late-order", deal_id="entry-deal",
            position_id="late-position", status="FILLED", side="BUY", volume=.18, fill_price=79944.58,
            sl=79895.81, tp=80009.77, risk_amount=8.78, commission=-4.68, timestamp=now)
        save_execution(db, filled)
        save_execution(db, filled)
        closed = ExecutionReport(position_id="late-position", deal_id="exit-deal", status="CLOSED",
                                 pnl=-9.23, commission=-4.67, timestamp=now)
        save_execution(db, closed)
        save_execution(db, closed)
        save_execution(db, filled)
        rows = db.scalars(select(Order).where(Order.signal_id == str(signal))).all()
        assert len(rows) == 2  # Preserve the original failed report as an audit record.
        actual = next(row for row in rows if row.status == "CLOSED")
        assert actual.pnl + actual.commission == pytest.approx(-18.58)
        assert actual.commission == pytest.approx(-9.35)
