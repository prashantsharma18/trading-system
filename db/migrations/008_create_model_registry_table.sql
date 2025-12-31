-- Migration 008: Add model_registry table for MLflow integration
-- Purpose: Track model versions, deployment status, and performance metrics
-- Created: 2025-12-30

CREATE TABLE IF NOT EXISTS monitoring.model_registry (
    id SERIAL PRIMARY KEY,

    -- MLflow identifiers
    model_name VARCHAR(100) NOT NULL,
    model_version VARCHAR(20) NOT NULL,
    mlflow_run_id VARCHAR(64) NOT NULL,

    -- Model metadata
    strategy_name VARCHAR(50) NOT NULL,
    universe_name VARCHAR(50) NOT NULL,  -- nifty100, nifty500, etc.
    feature_version VARCHAR(50) NOT NULL,  -- v1_baseline, v2_with_regime, v3_full_ml, etc.

    -- Training metadata
    training_start_date DATE NOT NULL,
    training_end_date DATE NOT NULL,
    num_training_samples INT,
    num_features INT,
    training_duration_sec NUMERIC(10, 2),

    -- Model metrics
    train_rmse NUMERIC(10, 6),
    val_rmse NUMERIC(10, 6),
    train_mae NUMERIC(10, 6),
    val_mae NUMERIC(10, 6),
    correlation NUMERIC(6, 4),
    overfitting_ratio NUMERIC(6, 4),  -- val_rmse / train_rmse

    -- Deployment status
    deployment_status VARCHAR(20) NOT NULL,  -- staging, production, archived, retired
    deployment_alias VARCHAR(50),  -- MLflow alias (staging, production)
    deployed_at TIMESTAMPTZ,
    deployed_by VARCHAR(100),

    -- Performance tracking (post-deployment)
    live_sharpe NUMERIC(6, 3),
    live_ic NUMERIC(6, 4),
    live_win_rate NUMERIC(4, 3),
    live_trades_count INT DEFAULT 0,

    -- Model artifacts
    model_path TEXT,  -- Path to pickle backup
    artifact_uri TEXT,  -- MLflow artifact URI

    -- Additional metadata
    description TEXT,
    tags JSONB,  -- Flexible metadata storage

    -- Audit fields
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW(),

    -- Constraints
    UNIQUE(model_name, model_version)
);

-- Indexes for common queries
CREATE INDEX IF NOT EXISTS idx_model_registry_model_name ON monitoring.model_registry (model_name, model_version);
CREATE INDEX IF NOT EXISTS idx_model_registry_status ON monitoring.model_registry (deployment_status, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_model_registry_strategy ON monitoring.model_registry (strategy_name, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_model_registry_mlflow_run ON monitoring.model_registry (mlflow_run_id);
CREATE INDEX IF NOT EXISTS idx_model_registry_created_at ON monitoring.model_registry (created_at DESC);

-- Function to auto-update updated_at timestamp
CREATE OR REPLACE FUNCTION update_model_registry_updated_at()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trigger_update_model_registry_updated_at
    BEFORE UPDATE ON monitoring.model_registry
    FOR EACH ROW
    EXECUTE FUNCTION update_model_registry_updated_at();

-- Comments for documentation
COMMENT ON TABLE monitoring.model_registry IS 'Tracks MLflow model versions, deployment status, and performance metrics';
COMMENT ON COLUMN monitoring.model_registry.model_name IS 'MLflow registered model name (e.g., gbdt_nifty500)';
COMMENT ON COLUMN monitoring.model_registry.model_version IS 'MLflow model version number';
COMMENT ON COLUMN monitoring.model_registry.mlflow_run_id IS 'MLflow run ID from training';
COMMENT ON COLUMN monitoring.model_registry.deployment_status IS 'Current deployment stage: staging, production, archived, retired';
COMMENT ON COLUMN monitoring.model_registry.deployment_alias IS 'MLflow alias assigned to this version';
COMMENT ON COLUMN monitoring.model_registry.overfitting_ratio IS 'Validation RMSE / Training RMSE (lower is better, >1.3 indicates overfitting)';
COMMENT ON COLUMN monitoring.model_registry.live_sharpe IS 'Post-deployment Sharpe ratio from live trading';
COMMENT ON COLUMN monitoring.model_registry.live_ic IS 'Post-deployment Information Coefficient';
COMMENT ON COLUMN monitoring.model_registry.tags IS 'Flexible JSONB field for custom metadata (hyperparameters, notes, etc.)';

-- Grant permissions
GRANT ALL PRIVILEGES ON monitoring.model_registry TO trader;
GRANT ALL PRIVILEGES ON SEQUENCE monitoring.model_registry_id_seq TO trader;
GRANT SELECT ON monitoring.model_registry TO trader_readonly;
