#!/bin/bash
# Deploy Prefect Flows
# Simple deployment script for automated workflows

set -e

echo "================================================"
echo "Deploying Prefect Automated Workflows"
echo "================================================"
echo ""

cd /app

echo "📋 Deploying: daily-health-check"
echo "   Schedule: 09:00 IST daily (03:30 UTC)"
prefect deploy flows/health_check.py:daily_health_check_flow \
    --name daily-health-check \
    --pool default \
    --cron "30 3 * * *" \
    --timezone "UTC" \
    --description "Daily system health validation before market open"

echo ""
echo "📋 Deploying: daily-data-refresh"
echo "   Schedule: 16:00 IST Mon-Fri (10:30 UTC)"
prefect deploy flows/automated_data_refresh.py:daily_data_refresh_flow \
    --name daily-data-refresh \
    --pool default \
    --cron "30 10 * * 1-5" \
    --timezone "UTC" \
    --description "Daily data refresh after market close"

echo ""
echo "📋 Deploying: weekly-model-retrain"
echo "   Schedule: Monday 18:00 IST (12:30 UTC)"
prefect deploy flows/automated_model_retrain.py:weekly_model_retrain_flow \
    --name weekly-model-retrain \
    --pool default \
    --cron "30 12 * * 1" \
    --timezone "UTC" \
    --description "Weekly model retraining with manual approval"

echo ""
echo "================================================"
echo "✅ Deployment Complete!"
echo "================================================"
echo ""
echo "📊 Current Deployments:"
prefect deployment ls

echo ""
echo "View in Prefect UI: http://localhost:4200"
echo ""
