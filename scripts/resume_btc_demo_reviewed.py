"""One-time, audited resumption explicitly requested after the BTC fee incident.

Run inside the API container. Never clears unrelated locks or promotes models.
"""
import json
from datetime import datetime, timedelta, timezone

from sqlalchemy import select

from app.config import get_settings
from app.db.models import OperatingNotice, Order, RiskLock, TelemetrySample
from app.db.session import SessionLocal
from app.services.execution_lease import reservation_count
from app.services.journal import account_hash
from app.services.operating_guard import operating_allowed


def main():
    settings = get_settings()
    login = "1514532782"
    now = datetime.now(timezone.utc)
    assert settings.account_allowlist == {login}
    assert settings.execution_mode.value == "DEMO_AUTO" and settings.demo_only and not settings.live_trading
    assert settings.btc_rule_trial_enabled and settings.btc_trial_cost_model_confirmed
    assert settings.btc_rule_trial_cash_cap <= 10 and settings.btc_rule_trial_risk_pct <= .02
    assert not settings.auto_promotion and settings.min_seconds_between_trades >= 3600
    assert reservation_count(settings, {login}) == 0
    with SessionLocal() as db:
        sample = db.scalar(select(TelemetrySample).where(TelemetrySample.account_hash == account_hash(login))
                           .order_by(TelemetrySample.timestamp.desc()).limit(1))
        assert sample and 0 <= (now - sample.timestamp).total_seconds() < 120
        obs = sample.payload["observation"]
        assert obs["server"] == "FTMO-Demo" and obs["initial_balance"] == 50000 and obs["currency"] == "USD"
        assert obs["positions_count"] == obs["pending_orders_count"] == 0
        assert obs["history_available"] and obs["algo_enabled"] and obs["ea_execution_enabled"]
        assert db.scalar(select(Order.id).where(Order.status == "FILLED").limit(1)) is None
        incident = db.scalar(select(Order).where(Order.mt5_position_id == "535898254"))
        assert incident and incident.status == "CLOSED" and abs(incident.pnl + incident.commission + 18.58) < .01
        assert operating_allowed(db, settings, "BTCUSD", now)[0]
        locks = db.scalars(select(RiskLock).where(RiskLock.expires_at.is_(None)).with_for_update()).all()
        assert {(lock.id, lock.type) for lock in locks} == {(1, "MANUAL_PAUSE"), (2, "EXECUTION_RISK_BREACH")}
        for lock in locks:
            lock.expires_at = now
            lock.lock_metadata = {**(lock.lock_metadata or {}), "reviewed_at": now.isoformat(),
                "resumption_authority": "Explicit user request to resume demo after incident disclosure",
                "resolution": "Position 535898254 closed/reconciled; fee-aware EA sizing verified; no ML promotion",
                "ea_sha256": "168e380b9078582a4a3a3d11054ecf51e6bd243c61ede303eead49ed333164b8"}
        db.add(OperatingNotice(symbol="BTCUSD", action="NOTE", starts_at=now, ends_at=now + timedelta(days=13),
            note="User explicitly requested BTC rule-only demo resumption after fee incident and negative holdout "
                 "disclosure. Incident locks 1/2 reviewed and expired, not deleted. Fee-aware sizing, $10 planned "
                 "risk, one position, 60-minute cooldown, loss locks and expiring news review remain. "
                 "Other symbols research only. Prior PAUSED note is historical; no ML model promoted.",
            source="User-authorized demo resumption / broker position 535898254 reconciled", created_at=now))
        db.commit()
        print(json.dumps({"resumed_at_utc": now.isoformat(), "expired_incident_lock_ids": [1, 2],
                          "symbol": "BTCUSD", "demo_only": True, "auto_promotion": False}))


if __name__ == "__main__":
    main()
