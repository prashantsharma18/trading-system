#!/bin/bash

# Fix script for common startup issues

set -e

echo "============================================"
echo "Trading System - Issue Fixer"
echo "============================================"
echo ""

# Colors
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
NC='\033[0m' # No Color

echo -e "${YELLOW}Stopping all services...${NC}"
docker-compose -f docker-compose.dev.yml down -v

echo ""
echo -e "${YELLOW}Fixing Prometheus permissions...${NC}"
chmod 644 monitoring/prometheus.yml

echo ""
echo -e "${YELLOW}Fixing init_db sql permissions...${NC}"
chmod 644 scripts/init_db.sql

echo ""
echo -e "${YELLOW}Cleaning up old volumes...${NC}"
docker volume prune -f

echo ""
echo -e "${YELLOW}Rebuilding services...${NC}"
docker-compose -f docker-compose.dev.yml build --no-cache worker

echo ""
echo -e "${YELLOW}Starting services...${NC}"
docker-compose -f docker-compose.dev.yml up -d

echo ""
echo -e "${YELLOW}Waiting for PostgreSQL to initialize (30 seconds)...${NC}"
sleep 30

echo ""
echo -e "${GREEN}Checking service health...${NC}"

# Check PostgreSQL
if docker-compose exec -T postgres pg_isready -U trader -d trading_system &> /dev/null; then
    echo -e "${GREEN}✓ PostgreSQL is ready${NC}"
else
    echo -e "${RED}❌ PostgreSQL is not ready${NC}"
    echo "Checking logs:"
    docker-compose logs postgres | tail -20
fi

# Check Redis
if docker-compose exec -T redis redis-cli ping &> /dev/null; then
    echo -e "${GREEN}✓ Redis is ready${NC}"
else
    echo -e "${RED}❌ Redis is not ready${NC}"
    docker-compose logs redis | tail -10
fi

# Check API
sleep 5
if curl -s http://localhost:8000/health &> /dev/null; then
    echo -e "${GREEN}✓ API is ready${NC}"
else
    echo -e "${YELLOW}⚠ API is not ready yet${NC}"
    echo "Checking logs:"
    docker-compose logs api | tail -20
fi

echo ""
echo -e "${GREEN}Fix script completed!${NC}"
echo ""
echo "If issues persist, check logs with:"
echo "  docker-compose logs <service-name>"
