CREATE TABLE IF NOT EXISTS execution_reconciliations (
 id BIGSERIAL PRIMARY KEY,
 signal_id VARCHAR(36) NOT NULL UNIQUE REFERENCES signals(id),
 account_hash VARCHAR(64) NOT NULL,
 reconciled_at TIMESTAMPTZ NOT NULL,
 outcome VARCHAR(80) NOT NULL,
 evidence JSON NOT NULL DEFAULT '{}'
);
CREATE INDEX IF NOT EXISTS ix_execution_reconciliations_account_time
 ON execution_reconciliations(account_hash, reconciled_at);
