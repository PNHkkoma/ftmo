"""One-time reconciliation of a known, expired, never-executed startup signal.

Run inside API container ONLY after stopping MT5 and manually verifying its
01:45:05.204 NON_EXECUTING_MODE log plus absent attempt/request outbox files.
Not a general orphan-lease cleanup tool. Refuses any subsequent trading activity.
"""
import json
from datetime import datetime, timezone

from sqlalchemy import func, select

from app.config import get_settings
from app.db.models import OperatingNotice, Order, Signal, TelemetrySample
from app.db.session import SessionLocal
from app.services.execution_lease import release_execution

SIGNAL_ID = "922fe30e-3b66-43af-9a72-7bc64abd946d"
LOGIN = "1514532782"


def main():
    now = datetime.now(timezone.utc)
    with SessionLocal() as db:
        signal = db.get(Signal, SIGNAL_ID)
        assert signal and signal.symbol == "BTCUSD" and signal.execution_mode == "DEMO_AUTO"
        assert datetime.fromisoformat(signal.response["expires_at"].replace("Z", "+00:00")) < now
        assert db.scalar(select(func.count()).select_from(Order)) == 0
        samples = db.scalars(select(TelemetrySample).where(
            TelemetrySample.account_hash == signal.account_hash,
            TelemetrySample.timestamp >= signal.timestamp).order_by(TelemetrySample.timestamp)).all()
        assert samples and (now - samples[-1].timestamp).total_seconds() < 900
        for sample in samples:
            obs = sample.payload["observation"]
            assert obs["server"] == "FTMO-Demo" and obs["balance"] == 50000
            assert obs["history_available"] and obs["trades_today"] == 0
            assert not obs["algo_enabled"] and obs["positions_count"] == obs["pending_orders_count"] == 0
        db.add(OperatingNotice(symbol="BTCUSD", action="NOTE", starts_at=now,
            ends_at=now, note=f"Reconciled expired startup lease {SIGNAL_ID}: Algo off, no requests/deals/positions. "
            "EA log 20260906 01:45:05.204 NON_EXECUTING_MODE. Signal retained for audit.",
            source="Manual deployment reconciliation", created_at=now))
        db.commit()
        released = release_execution(get_settings(), LOGIN, SIGNAL_ID)
        assert released, "Lease absent or belongs to another signal; no arbitrary deletion performed"
        print(json.dumps({"signal_id": SIGNAL_ID, "released": True, "observed_orders": 0,
                          "observed_positions": 0, "terminal_algo_enabled": False, "checked_at": now.isoformat()}))


if __name__ == "__main__":
    main()
