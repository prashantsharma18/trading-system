#!/bin/bash

# Trading System Quick Start Script
# This script sets up the development environment

set -e

echo "============================================"
echo "Trading System - Quick Start"
echo "============================================"
echo ""

# Colors
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
NC='\033[0m' # No Color

# Check prerequisites
echo "Checking prerequisites..."

if ! command -v docker &> /dev/null; then
    echo -e "${RED}❌ Docker not found. Please install Docker first.${NC}"
    exit 1
fi
echo -e "${GREEN}✓ Docker found${NC}"

if ! command -v docker-compose &> /dev/null; then
    echo -e "${RED}❌ Docker Compose not found. Please install Docker Compose first.${NC}"
    exit 1
fi
echo -e "${GREEN}✓ Docker Compose found${NC}"

# Create .env file if it doesn't exist
if [ ! -f .env ]; then
    echo ""
    echo -e "${YELLOW}Creating .env file from template...${NC}"
    cp .env.example .env
    echo -e "${GREEN}✓ Created .env file${NC}"
    echo -e "${YELLOW}⚠ Please edit .env file with your configuration before proceeding${NC}"
    echo ""
    read -p "Press enter to continue once you've configured .env..."
fi

# Create data directories
echo ""
echo "Creating data directories..."
mkdir -p data/raw/ohlcv
mkdir -p data/processed/features
mkdir -p data/models
mkdir -p logs
echo -e "${GREEN}✓ Data directories created${NC}"

# Start services
echo ""
echo "Starting services..."
echo "This may take a few minutes on first run..."
docker-compose -f docker-compose.dev.yml up -d

# Wait for services to be ready
echo ""
echo "Waiting for services to start..."
sleep 10

# Check service health
echo ""
echo "Checking service health..."

# Check PostgreSQL
if docker-compose exec -T postgres pg_isready -U trader &> /dev/null; then
    echo -e "${GREEN}✓ PostgreSQL is ready${NC}"
else
    echo -e "${RED}❌ PostgreSQL is not ready${NC}"
fi

# Check Redis
if docker-compose exec -T redis redis-cli ping &> /dev/null; then
    echo -e "${GREEN}✓ Redis is ready${NC}"
else
    echo -e "${RED}❌ Redis is not ready${NC}"
fi

# Check API
sleep 5
if curl -s http://localhost:8000/health &> /dev/null; then
    echo -e "${GREEN}✓ API is ready${NC}"
else
    echo -e "${YELLOW}⚠ API is not ready yet (may need more time)${NC}"
fi

echo ""
echo "============================================"
echo "Setup Complete!"
echo "============================================"
echo ""
echo "Services are running:"
echo "  • API:         http://localhost:8000"
echo "  • API Docs:    http://localhost:8000/docs"
echo "  • Dashboard:   http://localhost:8501"
echo "  • Grafana:     http://localhost:3000 (admin/admin)"
echo "  • MLflow:      http://localhost:5000"
echo "  • Jupyter:     http://localhost:8888"
echo ""
echo "Useful commands:"
echo "  • View logs:        docker-compose logs -f"
echo "  • Stop services:    docker-compose down"
echo "  • Restart:          docker-compose restart"
echo "  • Enter container:  docker-compose exec <service> bash"
echo ""
echo "Next steps:"
echo "  1. Check IMPLEMENTATION_GUIDE.md for detailed instructions"
echo "  2. Review trading-system-master-plan.md for strategy details"
echo "  3. Start implementing data ingestion pipeline"
echo ""
