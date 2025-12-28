-- ============================================================================
-- Workflow Monitoring Queries
-- Database-only monitoring for automated Prefect workflows
-- ============================================================================

-- ============================================================================
-- 1. WORKFLOW RUN SUMMARY
-- ============================================================================

-- Recent workflow runs summary (last 7 days)
SELECT
    flow_name,
    status,
    COUNT(*) as run_count,
    AVG(duration_seconds) as avg_duration_sec,
    MAX(started_at) as last_run
FROM monitoring.workflow_runs
WHERE started_at > NOW() - INTERVAL '7 days'
GROUP BY flow_name, status
ORDER BY flow_name, status;


-- ============================================================================
-- 2. RECENT FAILURES
-- ============================================================================

-- Failed runs in last 24 hours
SELECT
    flow_name,
    started_at,
    duration_seconds,
    error_message
FROM monitoring.workflow_runs
WHERE status = 'failed'
  AND started_at > NOW() - INTERVAL '24 hours'
ORDER BY started_at DESC;


-- All runs in last 24 hours (summary)
SELECT
    flow_name,
    started_at,
    completed_at,
    duration_seconds,
    status,
    CASE
        WHEN error_message IS NOT NULL THEN LEFT(error_message, 100)
        ELSE NULL
    END as error_preview
FROM monitoring.workflow_runs
WHERE started_at > NOW() - INTERVAL '24 hours'
ORDER BY started_at DESC;


-- ============================================================================
-- 3. WORKFLOW ALERTS
-- ============================================================================

-- Workflow alerts summary (last 7 days)
SELECT
    wr.flow_name,
    wa.alert_type,
    wa.component,
    COUNT(*) as alert_count,
    MAX(wa.created_at) as last_alert
FROM monitoring.workflow_alerts wa
JOIN monitoring.workflow_runs wr ON wa.workflow_run_id = wr.id
WHERE wa.created_at > NOW() - INTERVAL '7 days'
GROUP BY wr.flow_name, wa.alert_type, wa.component
ORDER BY alert_count DESC;


-- Recent errors and warnings (last 24 hours)
SELECT
    wr.flow_name,
    wa.alert_type,
    wa.component,
    wa.message,
    wa.created_at
FROM monitoring.workflow_alerts wa
JOIN monitoring.workflow_runs wr ON wa.workflow_run_id = wr.id
WHERE wa.created_at > NOW() - INTERVAL '24 hours'
  AND wa.alert_type IN ('error', 'warning')
ORDER BY wa.created_at DESC
LIMIT 50;


-- ============================================================================
-- 4. DATA FRESHNESS CHECKS
-- ============================================================================

-- Data freshness check (daily OHLCV data)
SELECT
    DATE(time) as date,
    COUNT(DISTINCT symbol) as symbol_count,
    COUNT(*) as total_records,
    MIN(close) as min_close,
    MAX(close) as max_close,
    SUM(volume) as total_volume
FROM market_data.daily_ohlcv
WHERE time > NOW() - INTERVAL '7 days'
GROUP BY DATE(time)
ORDER BY date DESC;


-- Missing trading days (Mon-Fri that have no data)
SELECT generate_series::date as missing_date
FROM generate_series(
    CURRENT_DATE - INTERVAL '30 days',
    CURRENT_DATE,
    '1 day'::interval
) generate_series
WHERE generate_series::date NOT IN (
    SELECT DISTINCT DATE(time) FROM market_data.daily_ohlcv
)
AND EXTRACT(DOW FROM generate_series) BETWEEN 1 AND 5  -- Mon-Fri only
ORDER BY missing_date DESC;


-- ============================================================================
-- 5. TASK PERFORMANCE
-- ============================================================================

-- Task performance by workflow (last 7 days)
SELECT
    wr.flow_name,
    tr.task_name,
    COUNT(*) as executions,
    AVG(tr.duration_seconds) as avg_duration,
    MAX(tr.duration_seconds) as max_duration,
    SUM(CASE WHEN tr.status = 'failed' THEN 1 ELSE 0 END) as failures,
    AVG(tr.retry_count) as avg_retries
FROM monitoring.task_runs tr
JOIN monitoring.workflow_runs wr ON tr.workflow_run_id = wr.id
WHERE tr.started_at > NOW() - INTERVAL '7 days'
GROUP BY wr.flow_name, tr.task_name
ORDER BY wr.flow_name, tr.task_name;


-- Slowest tasks (top 20)
SELECT
    wr.flow_name,
    tr.task_name,
    tr.duration_seconds,
    tr.started_at,
    tr.status
FROM monitoring.task_runs tr
JOIN monitoring.workflow_runs wr ON tr.workflow_run_id = wr.id
WHERE tr.started_at > NOW() - INTERVAL '7 days'
  AND tr.duration_seconds IS NOT NULL
ORDER BY tr.duration_seconds DESC
LIMIT 20;


-- ============================================================================
-- 6. WORKFLOW SUCCESS RATE
-- ============================================================================

-- Success rate by workflow (last 30 days)
SELECT
    flow_name,
    COUNT(*) as total_runs,
    SUM(CASE WHEN status = 'completed' THEN 1 ELSE 0 END) as completed,
    SUM(CASE WHEN status = 'warning' THEN 1 ELSE 0 END) as warnings,
    SUM(CASE WHEN status = 'failed' THEN 1 ELSE 0 END) as failed,
    ROUND(
        100.0 * SUM(CASE WHEN status = 'completed' THEN 1 ELSE 0 END) / COUNT(*),
        2
    ) as success_rate_pct
FROM monitoring.workflow_runs
WHERE started_at > NOW() - INTERVAL '30 days'
GROUP BY flow_name
ORDER BY flow_name;


-- ============================================================================
-- 7. DETAILED WORKFLOW RUN INSPECTION
-- ============================================================================

-- Get detailed info for a specific workflow run
-- Usage: Replace <workflow_run_id> with actual ID
/*
SELECT
    id,
    flow_name,
    run_id,
    status,
    started_at,
    completed_at,
    duration_seconds,
    parameters,
    result,
    error_message
FROM monitoring.workflow_runs
WHERE id = <workflow_run_id>;
*/


-- Get all tasks for a specific workflow run
-- Usage: Replace <workflow_run_id> with actual ID
/*
SELECT
    task_name,
    status,
    started_at,
    completed_at,
    duration_seconds,
    retry_count,
    error_message
FROM monitoring.task_runs
WHERE workflow_run_id = <workflow_run_id>
ORDER BY started_at;
*/


-- Get all alerts for a specific workflow run
-- Usage: Replace <workflow_run_id> with actual ID
/*
SELECT
    alert_type,
    component,
    message,
    details,
    created_at
FROM monitoring.workflow_alerts
WHERE workflow_run_id = <workflow_run_id>
ORDER BY created_at;
*/


-- ============================================================================
-- 8. SYSTEM HEALTH DASHBOARD
-- ============================================================================

-- Overall system health (today)
SELECT
    'Workflows' as metric,
    COUNT(*) as total,
    SUM(CASE WHEN status = 'completed' THEN 1 ELSE 0 END) as successful,
    SUM(CASE WHEN status = 'failed' THEN 1 ELSE 0 END) as failed
FROM monitoring.workflow_runs
WHERE started_at::date = CURRENT_DATE

UNION ALL

SELECT
    'Alerts' as metric,
    COUNT(*) as total,
    SUM(CASE WHEN alert_type = 'info' THEN 1 ELSE 0 END) as successful,
    SUM(CASE WHEN alert_type = 'error' THEN 1 ELSE 0 END) as failed
FROM monitoring.workflow_alerts
WHERE created_at::date = CURRENT_DATE;


-- Latest workflow run for each flow
SELECT DISTINCT ON (flow_name)
    flow_name,
    status,
    started_at,
    completed_at,
    duration_seconds,
    CASE
        WHEN error_message IS NOT NULL THEN LEFT(error_message, 100)
        ELSE NULL
    END as error_preview
FROM monitoring.workflow_runs
ORDER BY flow_name, started_at DESC;


-- ============================================================================
-- 9. TREND ANALYSIS
-- ============================================================================

-- Daily workflow execution trend (last 30 days)
SELECT
    DATE(started_at) as date,
    flow_name,
    COUNT(*) as runs,
    SUM(CASE WHEN status = 'completed' THEN 1 ELSE 0 END) as completed,
    SUM(CASE WHEN status = 'failed' THEN 1 ELSE 0 END) as failed,
    AVG(duration_seconds) as avg_duration
FROM monitoring.workflow_runs
WHERE started_at > NOW() - INTERVAL '30 days'
GROUP BY DATE(started_at), flow_name
ORDER BY date DESC, flow_name;


-- ============================================================================
-- 10. CLEANUP QUERIES (USE WITH CAUTION)
-- ============================================================================

-- Preview: Count records to be deleted (older than 90 days)
/*
SELECT
    'workflow_runs' as table_name,
    COUNT(*) as records_to_delete
FROM monitoring.workflow_runs
WHERE started_at < NOW() - INTERVAL '90 days'

UNION ALL

SELECT
    'task_runs' as table_name,
    COUNT(*) as records_to_delete
FROM monitoring.task_runs
WHERE started_at < NOW() - INTERVAL '90 days'

UNION ALL

SELECT
    'workflow_alerts' as table_name,
    COUNT(*) as records_to_delete
FROM monitoring.workflow_alerts
WHERE created_at < NOW() - INTERVAL '90 days';
*/


-- Cleanup: Delete old workflow logs (older than 90 days)
-- CAUTION: Uncomment and run manually when needed
/*
DELETE FROM monitoring.workflow_alerts WHERE created_at < NOW() - INTERVAL '90 days';
DELETE FROM monitoring.task_runs WHERE started_at < NOW() - INTERVAL '90 days';
DELETE FROM monitoring.workflow_runs WHERE started_at < NOW() - INTERVAL '90 days';
*/


-- Cleanup: Delete failed runs only (older than 30 days)
-- CAUTION: Uncomment and run manually when needed
/*
DELETE FROM monitoring.workflow_alerts WHERE workflow_run_id IN (
    SELECT id FROM monitoring.workflow_runs WHERE status = 'failed' AND started_at < NOW() - INTERVAL '30 days'
);
DELETE FROM monitoring.task_runs WHERE workflow_run_id IN (
    SELECT id FROM monitoring.workflow_runs WHERE status = 'failed' AND started_at < NOW() - INTERVAL '30 days'
);
DELETE FROM monitoring.workflow_runs WHERE status = 'failed' AND started_at < NOW() - INTERVAL '30 days';
*/
