ALTER TABLE signals ADD COLUMN IF NOT EXISTS feature_schema_version VARCHAR(30);
ALTER TABLE signals ADD COLUMN IF NOT EXISTS model_id VARCHAR(100);
ALTER TABLE signals ADD COLUMN IF NOT EXISTS expected_value_r DOUBLE PRECISION;
ALTER TABLE signals ADD COLUMN IF NOT EXISTS execution_mode VARCHAR(30) NOT NULL DEFAULT 'DRY_RUN';
ALTER TABLE signals ADD COLUMN IF NOT EXISTS account_snapshot JSON NOT NULL DEFAULT '{}';

CREATE TABLE IF NOT EXISTS market_bars (
 id BIGSERIAL PRIMARY KEY, symbol VARCHAR(20) NOT NULL, timeframe VARCHAR(10) NOT NULL,
 open_time_utc TIMESTAMPTZ NOT NULL, open DOUBLE PRECISION NOT NULL, high DOUBLE PRECISION NOT NULL,
 low DOUBLE PRECISION NOT NULL, close DOUBLE PRECISION NOT NULL, tick_volume DOUBLE PRECISION NOT NULL,
 spread DOUBLE PRECISION, source VARCHAR(30) NOT NULL, ingested_at TIMESTAMPTZ NOT NULL,
 UNIQUE(symbol,timeframe,open_time_utc)
);
CREATE INDEX IF NOT EXISTS ix_market_bars_lookup ON market_bars(symbol,timeframe,open_time_utc);

CREATE TABLE IF NOT EXISTS feature_vectors (
 id BIGSERIAL PRIMARY KEY, signal_timestamp TIMESTAMPTZ NOT NULL, symbol VARCHAR(20) NOT NULL,
 strategy_version VARCHAR(30) NOT NULL, feature_schema_version VARCHAR(30) NOT NULL,
 features_json JSON NOT NULL, created_at TIMESTAMPTZ NOT NULL
);
CREATE TABLE IF NOT EXISTS model_predictions (
 id BIGSERIAL PRIMARY KEY, signal_id VARCHAR(36) REFERENCES signals(id), model_id VARCHAR(100) NOT NULL,
 model_type VARCHAR(30) NOT NULL, raw_probability DOUBLE PRECISION NOT NULL,
 calibrated_probability DOUBLE PRECISION, decision_threshold DOUBLE PRECISION NOT NULL,
 created_at TIMESTAMPTZ NOT NULL
);
CREATE TABLE IF NOT EXISTS model_registry (
 model_id VARCHAR(100) PRIMARY KEY, status VARCHAR(20) NOT NULL, path TEXT NOT NULL,
 model_type VARCHAR(30) NOT NULL, feature_schema_version VARCHAR(30) NOT NULL,
 created_at TIMESTAMPTZ NOT NULL, metrics_json JSON NOT NULL, dataset_hash VARCHAR(64) NOT NULL,
 model_hash VARCHAR(64) NOT NULL, git_commit VARCHAR(64) NOT NULL,
 promoted_at TIMESTAMPTZ, retired_at TIMESTAMPTZ
);
CREATE TABLE IF NOT EXISTS execution_mode_history (
 id BIGSERIAL PRIMARY KEY, from_mode VARCHAR(30) NOT NULL, to_mode VARCHAR(30) NOT NULL,
 account_hash VARCHAR(64) NOT NULL, actor VARCHAR(100) NOT NULL, timestamp TIMESTAMPTZ NOT NULL,
 reason TEXT NOT NULL, metrics_snapshot_json JSON NOT NULL
);
