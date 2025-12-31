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
echo "📋 Deploying: weekly-model-retrain (Production - Nifty 500)"
echo "   Schedule: Monday 18:00 IST (12:30 UTC)"
echo "   Strategy: gbdt | Universe: nifty500 | Features: v3_full_ml"
prefect deploy flows/automated_model_retrain.py:weekly_model_retrain_flow \
    --name weekly-model-retrain \
    --pool default \
    --cron "30 12 * * 1" \
    --timezone "UTC" \
    --param strategy_name=gbdt \
    --param universe_name=nifty500 \
    --param feature_version=v3_full_ml \
    --description "Weekly GBDT model retraining on Nifty 500 with v3_full_ml features (manual approval required)" \
    --tag automated \
    --tag model-retrain \
    --tag weekly \
    --tag mlflow \
    --tag production

echo ""
echo "📋 Deploying: weekly-model-retrain-nifty100 (Testing)"
echo "   Schedule: Manual trigger only"
echo "   Strategy: gbdt | Universe: nifty100 | Features: v3_full_ml"
prefect deploy flows/automated_model_retrain.py:weekly_model_retrain_flow \
    --name weekly-model-retrain-nifty100 \
    --pool default \
    --param strategy_name=gbdt \
    --param universe_name=nifty100 \
    --param feature_version=v3_full_ml \
    --description "GBDT model retraining on Nifty 100 (manual trigger for testing)" \
    --tag model-retrain \
    --tag manual \
    --tag mlflow \
    --tag testing

echo ""
echo "📋 Deploying: weekly-model-retrain-experimental (Research)"
echo "   Schedule: Manual trigger only"
echo "   Strategy: gbdt | Universe: nifty500 | Features: v1_baseline"
prefect deploy flows/automated_model_retrain.py:weekly_model_retrain_flow \
    --name weekly-model-retrain-experimental \
    --pool default \
    --param strategy_name=gbdt \
    --param universe_name=nifty500 \
    --param feature_version=v1_baseline \
    --description "GBDT experimental feature set testing (manual trigger)" \
    --tag model-retrain \
    --tag experimental \
    --tag mlflow \
    --tag research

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
