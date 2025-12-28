# Prefect Automated Workflows Setup Guide

## Overview
This guide walks you through setting up automated daily/weekly workflows using Prefect 3.6.8.

## Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                    Prefect Server                           │
│                  (http://localhost:4200)                     │
└─────────────────────────────────────────────────────────────┘
                           │
          ┌────────────────┼────────────────┐
          │                │                │
          ▼                ▼                ▼
   ┌──────────┐    ┌──────────┐    ┌──────────┐
   │  Health  │    │   Data   │    │  Model   │
   │  Check   │    │  Refresh │    │ Retrain  │
   │  09:00   │    │  16:00   │    │  Mon 18:00│
   └──────────┘    └──────────┘    └──────────┘
          │                │                │
          └────────────────┼────────────────┘
                           ▼
                    Prefect Worker
                   (trading_worker)
```

## Workflows

### 1. Daily Health Check
- **Schedule**: 09:00 IST daily (03:30 UTC)
- **Purpose**: System validation before market opens
- **Checks**:
  - Database connectivity
  - Yesterday's data freshness
  - Disk space
  - Recent workflow failures

### 2. Daily Data Refresh
- **Schedule**: 16:00 IST Mon-Fri (10:30 UTC)
- **Purpose**: Fetch OHLCV data after market close
- **Features**:
  - Continue-on-warning strategy
  - Quality validation (80% success threshold)
  - Database logging only

### 3. Weekly Model Retrain
- **Schedule**: Monday 18:00 IST (12:30 UTC)
- **Purpose**: Retrain models with fresh features
- **Features**:
  - **Manual approval gate** before deployment
  - Feature freshness check
  - Pause for user review in UI

## Setup Steps

### Step 1: Ensure Prefect Server is Running

```bash
# Check if Prefect server is up
docker ps | grep prefect_server

# If not, start it
docker-compose -f docker-compose.dev.yml up -d prefect-server
```

Verify at: http://localhost:4200

### Step 2: Run Setup Script

```bash
# This creates work pool and deploys all flows
docker exec trading_worker bash /app/scripts/production/deploy_flows.sh
```

The script will:
1. Create 'default' work pool
2. Deploy all 3 workflows
3. Configure schedules

### Step 3: Start Worker

```bash
# Recreate worker with correct command
docker-compose -f docker-compose.dev.yml up -d --force-recreate worker

# Verify worker is running
docker logs trading_worker --tail 20
```

You should see: `Worker 'xxx' started! Polling for work from work pool 'default'...`

### Step 4: Verify Deployments

```bash
# List deployments
docker exec trading_worker prefect deployment ls
```

You should see:
- `daily-health-check/daily-health-check`
- `daily-data-refresh/daily-data-refresh`
- `weekly-model-retrain/weekly-model-retrain`

## Testing

### Manual Test Run

```bash
# Trigger health check flow
docker exec trading_worker prefect deployment run daily-health-check/daily-health-check

# Watch in UI
# http://localhost:4200/runs
```

### Check Database Logs

```sql
-- View recent workflow runs
SELECT
    flow_name,
    status,
    started_at,
    duration_seconds
FROM monitoring.workflow_runs
ORDER BY started_at DESC
LIMIT 10;

-- View alerts
SELECT * FROM monitoring.workflow_alerts
ORDER BY created_at DESC
LIMIT 20;
```

## Approving Model Deployments

When the weekly model retrain runs:

1. Flow will train model and pause
2. Go to Prefect UI: http://localhost:4200
3. Navigate to the paused flow run
4. Review model metrics:
   - Train accuracy
   - Validation accuracy
   - Sharpe ratio
5. Click "Resume" and approve/reject

## Monitoring

### Prefect UI Dashboard
- **URL**: http://localhost:4200
- **Features**:
  - Flow run history
  - Task execution details
  - Manual approval interface
  - Logs and artifacts

### Database Queries
Use queries from `scripts/monitoring/queries.sql`:

```bash
# Connect to database
docker exec -it trading_postgres psql -U trader -d trading_system

# Run queries
\i /app/scripts/monitoring/queries.sql
```

## Troubleshooting

### Worker Not Starting

```bash
# Check logs
docker logs trading_worker --tail 50

# Common issues:
# - Work pool doesn't exist → Run setup script
# - Wrong command → Should be 'prefect worker start -p default'
# - API URL not set → Check PREFECT_API_URL env var
```

### Deployments Not Showing

```bash
# Check if work pool exists
docker exec trading_worker prefect work-pool ls

# If not, run setup script
docker exec trading_worker bash /app/scripts/production/deploy_flows.sh
```

### Flow Runs Failing

```bash
# Check flow run logs in UI
# Or query database:
SELECT * FROM monitoring.workflow_runs
WHERE status = 'failed'
ORDER BY started_at DESC;
```

## Cleanup

### Pause All Deployments

```bash
docker exec trading_worker prefect deployment pause daily-health-check
docker exec trading_worker prefect deployment pause daily-data-refresh
docker exec trading_worker prefect deployment pause weekly-model-retrain
```

### Clear Old Logs

```sql
-- Delete logs older than 90 days
DELETE FROM monitoring.workflow_alerts
WHERE created_at < NOW() - INTERVAL '90 days';

DELETE FROM monitoring.task_runs
WHERE started_at < NOW() - INTERVAL '90 days';

DELETE FROM monitoring.workflow_runs
WHERE started_at < NOW() - INTERVAL '90 days';
```

## Schedule Reference

All times in IST (UTC+5:30):

| Flow | Day | Time IST | Time UTC | Cron UTC |
|------|-----|----------|----------|----------|
| Health Check | Daily | 09:00 | 03:30 | `30 3 * * *` |
| Data Refresh | Mon-Fri | 16:00 | 10:30 | `30 10 * * 1-5` |
| Model Retrain | Monday | 18:00 | 12:30 | `30 12 * * 1` |

## Files Reference

- **Flows**: `flows/*.py`
- **Setup Script**: `scripts/production/deploy_flows.sh`
- **Monitoring Queries**: `scripts/monitoring/queries.sql`
- **Docker Compose**: `docker-compose.dev.yml`
- **Logger**: `lib/monitoring/workflow_logger.py`
- **Migration**: `db/migrations/007_create_workflow_logging.sql`

## Support

For issues or questions:
1. Check Prefect UI logs
2. Check database monitoring tables
3. Review this guide
4. Check worker container logs
