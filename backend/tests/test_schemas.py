from datetime import datetime, timezone
from uuid import uuid4

import pytest
from pydantic import ValidationError

from app.domain.schemas import ExecutionReport


def filled_report(**changes) -> dict:
    values = {
        "signal_id": uuid4(),
        "position_id": "9001",
        "order_id": "1001",
        "deal_id": "2001",
        "status": "FILLED",
        "side": "BUY",
        "fill_price": 1.10,
        "volume": 0.5,
        "risk_amount": 250,
        "sl": 1.09,
        "tp": 1.11,
        "timestamp": datetime.now(timezone.utc),
    }
    values.update(changes)
    return values


def test_filled_report_requires_broker_protection():
    with pytest.raises(ValidationError, match="filled reports require"):
        ExecutionReport(**filled_report(sl=None))


def test_filled_report_validates_price_direction():
    with pytest.raises(ValidationError, match="SL < fill < TP"):
        ExecutionReport(**filled_report(sl=1.101))


def test_closed_report_can_correlate_by_position_after_restart():
    report = ExecutionReport(
        position_id="9001",
        deal_id="2002",
        status="CLOSED",
        pnl=100,
        timestamp=datetime.now(timezone.utc),
    )
    assert report.signal_id is None
