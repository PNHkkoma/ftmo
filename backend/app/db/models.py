from datetime import date, datetime
from uuid import uuid4

from sqlalchemy import JSON, Date, DateTime, Float, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from .session import Base


class Signal(Base):
    __tablename__ = "signals"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    idempotency_key: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    account_hash: Mapped[str] = mapped_column(String(64), index=True)
    account_snapshot: Mapped[dict] = mapped_column(JSON, default=dict)
    symbol: Mapped[str] = mapped_column(String(20))
    candidate_direction: Mapped[str] = mapped_column(String(10))
    local_features: Mapped[dict] = mapped_column(JSON)
    ai_decision: Mapped[str] = mapped_column(String(20))
    ai_confidence: Mapped[float | None] = mapped_column(Float, nullable=True)
    risk_decision: Mapped[str] = mapped_column(String(20))
    final_decision: Mapped[str] = mapped_column(String(10))
    reason_codes: Mapped[list] = mapped_column(JSON)
    strategy_version: Mapped[str] = mapped_column(String(30), default="baseline-v1")
    response: Mapped[dict] = mapped_column(JSON)
    feature_schema_version: Mapped[str | None] = mapped_column(String(30), nullable=True)
    model_id: Mapped[str | None] = mapped_column(String(100), nullable=True)
    expected_value_r: Mapped[float | None] = mapped_column(Float, nullable=True)
    execution_mode: Mapped[str] = mapped_column(String(30), default="DRY_RUN")


class Order(Base):
    __tablename__ = "orders"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    signal_id: Mapped[str] = mapped_column(ForeignKey("signals.id"), index=True)
    mt5_order_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    mt5_deal_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    mt5_position_id: Mapped[str | None] = mapped_column(String(64), unique=True, nullable=True)
    status: Mapped[str] = mapped_column(String(20))
    side: Mapped[str | None] = mapped_column(String(10), nullable=True)
    volume: Mapped[float | None] = mapped_column(Float, nullable=True)
    risk_amount: Mapped[float | None] = mapped_column(Float, nullable=True)
    entry: Mapped[float | None] = mapped_column(Float, nullable=True)
    sl: Mapped[float | None] = mapped_column(Float, nullable=True)
    tp: Mapped[float | None] = mapped_column(Float, nullable=True)
    commission: Mapped[float] = mapped_column(Float, default=0)
    slippage: Mapped[float | None] = mapped_column(Float, nullable=True)
    opened_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    pnl: Mapped[float | None] = mapped_column(Float, nullable=True)
    pnl_r: Mapped[float | None] = mapped_column(Float, nullable=True)
    close_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    error_code: Mapped[str | None] = mapped_column(String(100), nullable=True)


class TelemetrySample(Base):
    __tablename__ = "telemetry_samples"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    account_hash: Mapped[str] = mapped_column(String(64), index=True)
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    payload: Mapped[dict] = mapped_column(JSON)


class DailyStat(Base):
    __tablename__ = "daily_stats"
    date: Mapped[date] = mapped_column(Date, primary_key=True)
    starting_balance: Mapped[float] = mapped_column(Float)
    ending_balance: Mapped[float] = mapped_column(Float)
    max_equity: Mapped[float] = mapped_column(Float)
    min_equity: Mapped[float] = mapped_column(Float)
    realized_pnl: Mapped[float] = mapped_column(Float)
    max_drawdown_pct: Mapped[float] = mapped_column(Float)
    trade_count: Mapped[int] = mapped_column(Integer)


class RiskLock(Base):
    __tablename__ = "risk_locks"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    type: Mapped[str] = mapped_column(String(50), index=True)
    activated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    reason: Mapped[str] = mapped_column(Text)
    lock_metadata: Mapped[dict] = mapped_column("metadata", JSON, default=dict)


class MarketBar(Base):
    __tablename__ = "market_bars"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    symbol: Mapped[str] = mapped_column(String(20), index=True)
    timeframe: Mapped[str] = mapped_column(String(10), index=True)
    open_time_utc: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    open: Mapped[float] = mapped_column(Float)
    high: Mapped[float] = mapped_column(Float)
    low: Mapped[float] = mapped_column(Float)
    close: Mapped[float] = mapped_column(Float)
    tick_volume: Mapped[float] = mapped_column(Float)
    spread: Mapped[float | None] = mapped_column(Float, nullable=True)
    source: Mapped[str] = mapped_column(String(30))
    ingested_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))

    __table_args__ = (UniqueConstraint("symbol", "timeframe", "open_time_utc"),)


class FeatureVector(Base):
    __tablename__ = "feature_vectors"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    signal_timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    symbol: Mapped[str] = mapped_column(String(20), index=True)
    strategy_version: Mapped[str] = mapped_column(String(30))
    feature_schema_version: Mapped[str] = mapped_column(String(30))
    features_json: Mapped[dict] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class ModelPrediction(Base):
    __tablename__ = "model_predictions"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    signal_id: Mapped[str | None] = mapped_column(ForeignKey("signals.id"), index=True, nullable=True)
    model_id: Mapped[str] = mapped_column(String(100), index=True)
    model_type: Mapped[str] = mapped_column(String(30))
    raw_probability: Mapped[float] = mapped_column(Float)
    calibrated_probability: Mapped[float | None] = mapped_column(Float, nullable=True)
    decision_threshold: Mapped[float] = mapped_column(Float)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class ModelRegistry(Base):
    __tablename__ = "model_registry"
    model_id: Mapped[str] = mapped_column(String(100), primary_key=True)
    status: Mapped[str] = mapped_column(String(20), index=True)
    path: Mapped[str] = mapped_column(Text)
    model_type: Mapped[str] = mapped_column(String(30))
    feature_schema_version: Mapped[str] = mapped_column(String(30))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    metrics_json: Mapped[dict] = mapped_column(JSON)
    dataset_hash: Mapped[str] = mapped_column(String(64))
    model_hash: Mapped[str] = mapped_column(String(64))
    git_commit: Mapped[str] = mapped_column(String(64))
    promoted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    retired_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class ExecutionModeHistory(Base):
    __tablename__ = "execution_mode_history"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    from_mode: Mapped[str] = mapped_column(String(30))
    to_mode: Mapped[str] = mapped_column(String(30))
    account_hash: Mapped[str] = mapped_column(String(64), index=True)
    actor: Mapped[str] = mapped_column(String(100))
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    reason: Mapped[str] = mapped_column(Text)
    metrics_snapshot_json: Mapped[dict] = mapped_column(JSON)


class ExecutionReconciliation(Base):
    """An operator-reviewed conclusion for an expired, unreported instruction."""

    __tablename__ = "execution_reconciliations"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    signal_id: Mapped[str] = mapped_column(ForeignKey("signals.id"), unique=True, index=True)
    account_hash: Mapped[str] = mapped_column(String(64), index=True)
    reconciled_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    outcome: Mapped[str] = mapped_column(String(80))
    evidence: Mapped[dict] = mapped_column(JSON, default=dict)


class OperatingNotice(Base):
    __tablename__ = "operating_notices"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    symbol: Mapped[str] = mapped_column(String(20), index=True)
    action: Mapped[str] = mapped_column(String(20))
    starts_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    ends_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    note: Mapped[str] = mapped_column(Text)
    source: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
