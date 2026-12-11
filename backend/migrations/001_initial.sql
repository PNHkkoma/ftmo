CREATE TABLE IF NOT EXISTS signals (
    id VARCHAR(36) PRIMARY KEY,
    idempotency_key VARCHAR(255) NOT NULL UNIQUE,
    timestamp TIMESTAMPTZ NOT NULL,
    account_hash VARCHAR(64) NOT NULL,
    symbol VARCHAR(20) NOT NULL,
    candidate_direction VARCHAR(10) NOT NULL,
    local_features JSON NOT NULL,
    ai_decision VARCHAR(20) NOT NULL,
    ai_confidence DOUBLE PRECISION,
    risk_decision VARCHAR(20) NOT NULL,
    final_decision VARCHAR(10) NOT NULL,
    reason_codes JSON NOT NULL,
    strategy_version VARCHAR(30) NOT NULL DEFAULT 'baseline-v1',
    response JSON NOT NULL
);

CREATE INDEX IF NOT EXISTS ix_signals_idempotency_key ON signals (idempotency_key);
CREATE INDEX IF NOT EXISTS ix_signals_account_hash ON signals (account_hash);

CREATE TABLE IF NOT EXISTS orders (
    id BIGSERIAL PRIMARY KEY,
    signal_id VARCHAR(36) NOT NULL REFERENCES signals(id),
    mt5_order_id VARCHAR(64),
    mt5_deal_id VARCHAR(64),
    mt5_position_id VARCHAR(64) UNIQUE,
    status VARCHAR(20) NOT NULL,
    side VARCHAR(10),
    volume DOUBLE PRECISION,
    risk_amount DOUBLE PRECISION,
    entry DOUBLE PRECISION,
    sl DOUBLE PRECISION,
    tp DOUBLE PRECISION,
    commission DOUBLE PRECISION NOT NULL DEFAULT 0,
    slippage DOUBLE PRECISION,
    opened_at TIMESTAMPTZ NOT NULL,
    closed_at TIMESTAMPTZ,
    pnl DOUBLE PRECISION,
    pnl_r DOUBLE PRECISION,
    close_reason TEXT,
    error_code VARCHAR(100)
);

CREATE INDEX IF NOT EXISTS ix_orders_signal_id ON orders (signal_id);

CREATE TABLE IF NOT EXISTS daily_stats (
    date DATE PRIMARY KEY,
    starting_balance DOUBLE PRECISION NOT NULL,
    ending_balance DOUBLE PRECISION NOT NULL,
    max_equity DOUBLE PRECISION NOT NULL,
    min_equity DOUBLE PRECISION NOT NULL,
    realized_pnl DOUBLE PRECISION NOT NULL,
    max_drawdown_pct DOUBLE PRECISION NOT NULL,
    trade_count INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS risk_locks (
    id BIGSERIAL PRIMARY KEY,
    type VARCHAR(50) NOT NULL,
    activated_at TIMESTAMPTZ NOT NULL,
    expires_at TIMESTAMPTZ,
    reason TEXT NOT NULL,
    metadata JSON NOT NULL DEFAULT '{}'
);

CREATE INDEX IF NOT EXISTS ix_risk_locks_type ON risk_locks (type);
