#!/bin/bash
# Prefect Setup Script
# Sets up work pools and deploys automated workflows

set -e

echo "================================================"
echo "Prefect Automated Workflows Setup"
echo "================================================"
echo ""

# Wait for Prefect server to be ready
echo "⏳ Waiting for Prefect server to be ready..."
max_attempts=30
attempt=0
while [ $attempt -lt $max_attempts ]; do
    if prefect profile inspect 2>/dev/null | grep -q "PREFECT_API_URL"; then
        echo "✅ Prefect server is ready"
        break
    fi
    attempt=$((attempt + 1))
    echo "   Attempt $attempt/$max_attempts..."
    sleep 2
done

if [ $attempt -eq $max_attempts ]; then
    echo "❌ Prefect server failed to start"
    exit 1
fi

echo ""
echo "================================================"
echo "1. Creating Work Pool"
echo "================================================"

# Check if work pool exists
if prefect work-pool ls | grep -q "default"; then
    echo "⏭️  Work pool 'default' already exists"
else
    echo "📦 Creating 'default' work pool (type: process)..."
    prefect work-pool create default --type process
    echo "✅ Work pool created"
fi

echo ""
echo "================================================"
echo "2. Deploying Flows"
echo "================================================"

# Deploy each flow individually
cd /app

echo ""
echo "📋 Deploying: daily-health-check"
prefect deploy flows/health_check.py:daily_health_check_flow \
    --name daily-health-check \
    --pool default \
    --cron "30 3 * * *" \
    --timezone "UTC" \
    --description "Daily system health validation before market open"

echo ""
echo "📋 Deploying: daily-data-refresh"
prefect deploy flows/automated_data_refresh.py:daily_data_refresh_flow \
    --name daily-data-refresh \
    --pool default \
    --cron "30 10 * * 1-5" \
    --timezone "UTC" \
    --description "Daily data refresh after market close (Mon-Fri)"

echo ""
echo "📋 Deploying: weekly-model-retrain"
prefect deploy flows/automated_model_retrain.py:weekly_model_retrain_flow \
    --name weekly-model-retrain \
    --pool default \
    --cron "30 12 * * 1" \
    --timezone "UTC" \
    --description "Weekly model retraining with manual approval (Mondays)"

echo ""
echo "================================================"
echo "3. Verification"
echo "================================================"
echo ""
echo "📊 Current Deployments:"
prefect deployment ls

echo ""
echo "================================================"
echo "✅ Setup Complete!"
echo "================================================"
echo ""
echo "Next steps:"
echo "  1. Prefect UI: http://localhost:4200"
echo "  2. Start worker: prefect worker start -p default"
echo "  3. Monitor workflows in the UI"
echo ""
echo "Manual test run:"
echo "  prefect deployment run daily-health-check/daily-health-check"
echo ""
