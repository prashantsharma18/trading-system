#!/bin/bash

# Verification script to check if all services are working correctly

echo "============================================"
echo "Trading System - Setup Verification"
echo "============================================"
echo ""

# Colors
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
NC='\033[0m' # No Color

ERRORS=0

# Function to check service
check_service() {
    local service=$1
    local check_command=$2

    if eval "$check_command" &> /dev/null; then
        echo -e "${GREEN}✓ $service is working${NC}"
        return 0
    else
        echo -e "${RED}✗ $service is NOT working${NC}"
        ERRORS=$((ERRORS + 1))
        return 1
    fi
}

# Function to check HTTP endpoint
check_http() {
    local name=$1
    local url=$2

    if curl -s -f "$url" > /dev/null 2>&1; then
        echo -e "${GREEN}✓ $name is accessible${NC}"
        return 0
    else
        echo -e "${RED}✗ $name is NOT accessible${NC}"
        ERRORS=$((ERRORS + 1))
        return 1
    fi
}

echo "Checking Docker services..."
echo ""

# Check if docker-compose is running
if ! docker-compose ps | grep -q "Up"; then
    echo -e "${RED}✗ No services are running!${NC}"
    echo "Run: docker-compose up -d"
    exit 1
fi

# Check PostgreSQL
echo "1. PostgreSQL:"
check_service "PostgreSQL Connection" "docker-compose exec -T postgres pg_isready -U trader -d trading_system"

if [ $? -eq 0 ]; then
    # Check if tables exist
    if docker-compose exec -T postgres psql -U trader -d trading_system -c "\dt raw_data.ohlcv" 2>&1 | grep -q "ohlcv"; then
        echo -e "   ${GREEN}✓ Database tables initialized${NC}"
    else
        echo -e "   ${YELLOW}⚠ Database tables may not be initialized${NC}"
        ERRORS=$((ERRORS + 1))
    fi
fi
echo ""

# Check Redis
echo "2. Redis:"
check_service "Redis Connection" "docker-compose exec -T redis redis-cli ping"
echo ""

# Check API
echo "3. API:"
check_http "API Root" "http://localhost:8000/"
check_http "API Health" "http://localhost:8000/health"
check_http "API Docs" "http://localhost:8000/docs"
echo ""

# Check Dashboard
echo "4. Streamlit Dashboard:"
check_http "Dashboard" "http://localhost:8501/_stcore/health"
echo ""

# Check MLflow
echo "5. MLflow:"
check_http "MLflow" "http://localhost:5000"
echo ""

# Check Prometheus
echo "6. Prometheus:"
check_http "Prometheus" "http://localhost:9090/-/healthy"
echo ""

# Check Grafana
echo "7. Grafana:"
check_http "Grafana" "http://localhost:3000/api/health"
echo ""

# Check Jupyter
echo "8. Jupyter:"
if curl -s http://localhost:8888 | grep -q "Jupyter"; then
    echo -e "${GREEN}✓ Jupyter is accessible${NC}"
else
    echo -e "${YELLOW}⚠ Jupyter may not be accessible (this is OK)${NC}"
fi
echo ""

# Summary
echo "============================================"
if [ $ERRORS -eq 0 ]; then
    echo -e "${GREEN}✓ All critical services are working!${NC}"
    echo ""
    echo "You can access:"
    echo "  • API:       http://localhost:8000/docs"
    echo "  • Dashboard: http://localhost:8501"
    echo "  • Grafana:   http://localhost:3000 (admin/admin)"
    echo "  • MLflow:    http://localhost:5000"
    echo "  • Jupyter:   http://localhost:8888"
    echo ""
    echo "Next steps:"
    echo "  1. Review GETTING_STARTED.md"
    echo "  2. Follow IMPLEMENTATION_GUIDE.md"
    echo "  3. Start implementing Phase 1: Data ingestion"
else
    echo -e "${RED}✗ Found $ERRORS issue(s)${NC}"
    echo ""
    echo "Troubleshooting steps:"
    echo "  1. Check logs: docker-compose logs <service>"
    echo "  2. Run fix script: ./scripts/fix_issues.sh"
    echo "  3. Review TROUBLESHOOTING.md"
    echo "  4. Try complete reset: docker-compose down -v && docker-compose up -d"
fi
echo "============================================"

exit $ERRORS
