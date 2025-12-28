-- Migration 007: Workflow Logging Tables
-- Creates comprehensive logging infrastructure for automated Prefect workflows
-- Supports database-only logging per user preference (no email/Slack)

-- Workflow execution tracking
CREATE TABLE IF NOT EXISTS monitoring.workflow_runs (
    id SERIAL PRIMARY KEY,
    flow_name VARCHAR(100) NOT NULL,
    run_id VARCHAR(100) UNIQUE NOT NULL,  -- Prefect flow run ID
    status VARCHAR(50) NOT NULL,  -- running, completed, failed, warning
    started_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    completed_at TIMESTAMPTZ,
    duration_seconds INTEGER,
    parameters JSONB,  -- Flow parameters
    result JSONB,  -- Flow return value
    error_message TEXT,
    metadata JSONB,  -- Additional context
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- Task-level execution tracking
CREATE TABLE IF NOT EXISTS monitoring.task_runs (
    id SERIAL PRIMARY KEY,
    workflow_run_id INTEGER REFERENCES monitoring.workflow_runs(id) ON DELETE CASCADE,
    task_name VARCHAR(100) NOT NULL,
    task_run_id VARCHAR(100),  -- Prefect task run ID
    status VARCHAR(50) NOT NULL,  -- running, completed, failed
    started_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    completed_at TIMESTAMPTZ,
    duration_seconds INTEGER,
    retry_count INTEGER DEFAULT 0,
    error_message TEXT,
    metadata JSONB,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- Workflow warnings and alerts
CREATE TABLE IF NOT EXISTS monitoring.workflow_alerts (
    id SERIAL PRIMARY KEY,
    workflow_run_id INTEGER REFERENCES monitoring.workflow_runs(id) ON DELETE CASCADE,
    alert_type VARCHAR(50) NOT NULL,  -- warning, error, info
    component VARCHAR(100),  -- data_fetch, validation, feature_gen, model_train
    message TEXT NOT NULL,
    details JSONB,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- Indexes for efficient querying
CREATE INDEX IF NOT EXISTS idx_workflow_runs_flow_started
    ON monitoring.workflow_runs(flow_name, started_at DESC);

CREATE INDEX IF NOT EXISTS idx_workflow_runs_status
    ON monitoring.workflow_runs(status);

CREATE INDEX IF NOT EXISTS idx_workflow_runs_started_at
    ON monitoring.workflow_runs(started_at DESC);

CREATE INDEX IF NOT EXISTS idx_task_runs_workflow_id
    ON monitoring.task_runs(workflow_run_id);

CREATE INDEX IF NOT EXISTS idx_task_runs_status
    ON monitoring.task_runs(status);

CREATE INDEX IF NOT EXISTS idx_alerts_workflow_id
    ON monitoring.workflow_alerts(workflow_run_id);

CREATE INDEX IF NOT EXISTS idx_alerts_created
    ON monitoring.workflow_alerts(created_at DESC);

CREATE INDEX IF NOT EXISTS idx_alerts_type_component
    ON monitoring.workflow_alerts(alert_type, component);

-- Trigger to auto-update updated_at timestamp
CREATE OR REPLACE FUNCTION update_workflow_runs_timestamp()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER workflow_runs_updated_at
    BEFORE UPDATE ON monitoring.workflow_runs
    FOR EACH ROW
    EXECUTE FUNCTION update_workflow_runs_timestamp();

CREATE OR REPLACE FUNCTION update_task_runs_timestamp()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER task_runs_updated_at
    BEFORE UPDATE ON monitoring.task_runs
    FOR EACH ROW
    EXECUTE FUNCTION update_task_runs_timestamp();

-- Grant permissions
GRANT SELECT, INSERT, UPDATE, DELETE ON monitoring.workflow_runs TO trading_user;
GRANT SELECT, INSERT, UPDATE, DELETE ON monitoring.task_runs TO trading_user;
GRANT SELECT, INSERT, UPDATE, DELETE ON monitoring.workflow_alerts TO trading_user;
GRANT USAGE, SELECT ON SEQUENCE monitoring.workflow_runs_id_seq TO trading_user;
GRANT USAGE, SELECT ON SEQUENCE monitoring.task_runs_id_seq TO trading_user;
GRANT USAGE, SELECT ON SEQUENCE monitoring.workflow_alerts_id_seq TO trading_user;

-- Comments for documentation
COMMENT ON TABLE monitoring.workflow_runs IS 'Tracks Prefect workflow execution with database-only logging';
COMMENT ON TABLE monitoring.task_runs IS 'Tracks individual task execution within workflows';
COMMENT ON TABLE monitoring.workflow_alerts IS 'Stores workflow warnings, errors, and info messages';
COMMENT ON COLUMN monitoring.workflow_runs.status IS 'Workflow status: running, completed, failed, warning';
COMMENT ON COLUMN monitoring.workflow_alerts.alert_type IS 'Alert severity: warning, error, info';
COMMENT ON COLUMN monitoring.workflow_alerts.component IS 'System component: data_fetch, validation, feature_gen, model_train';
