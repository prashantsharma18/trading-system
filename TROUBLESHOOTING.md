# Troubleshooting Guide

This guide helps you fix common issues when setting up the trading system.

## Quick Fix Script

If you're experiencing startup issues, run this first:

```bash
./scripts/fix_issues.sh
```

## Issue 1: PostgreSQL Database Connection Error

**Error:** `FATAL: database "trader" does not exist`

**Cause:** Database name mismatch or initialization issue

**Fix:**
```bash
# Stop all services
docker-compose down -v

# Remove old volumes
docker volume rm trading-system_postgres_data

# Start fresh
docker-compose up -d postgres

# Wait for initialization
sleep 30

# Verify database exists
docker-compose exec postgres psql -U trader -d trading_system -c "SELECT 1"

# If successful, start other services
docker-compose up -d
```

## Issue 2: Prefect Worker - Missing Module 'griffe.dataclasses'

**Error:** `ModuleNotFoundError: No module named 'griffe.dataclasses'`

**Cause:** Missing dependency in Prefect 2.14.4

**Fix:**
```bash
# The worker/requirements.txt has been updated with griffe==0.38.1

# Rebuild the worker container
docker-compose build --no-cache worker

# Restart
docker-compose up -d worker
```

## Issue 3: Prometheus Permission Denied

**Error:** `open /etc/prometheus/prometheus.yml: permission denied`

**Cause:** File ownership/permission issue

**Fix:**
```bash
# Fix file permissions
chmod 644 monitoring/prometheus.yml

# Updated docker-compose.dev.yml now uses user: "nobody"
# Restart prometheus
docker-compose restart prometheus
```

## Issue 4: API Not Starting

**Symptoms:** API container keeps restarting or exits immediately

**Diagnostic:**
```bash
# Check logs
docker-compose logs api

# Common causes:
# 1. Database not ready
# 2. Import errors
# 3. Missing environment variables
```

**Fix:**
```bash
# Ensure database is running first
docker-compose up -d postgres redis
sleep 20

# Then start API
docker-compose up -d api

# Check logs
docker-compose logs -f api
```

## Issue 5: Services Can't Connect to Each Other

**Symptoms:** API can't reach Postgres, Worker can't reach Redis, etc.

**Cause:** Docker network issues

**Fix:**
```bash
# Recreate network
docker-compose down
docker network prune -f
docker-compose up -d
```

## Issue 6: Port Already in Use

**Error:** `Bind for 0.0.0.0:8000 failed: port is already allocated`

**Cause:** Another service using the same port

**Fix:**
```bash
# Find what's using the port (e.g., 8000)
lsof -i :8000  # On macOS/Linux
netstat -ano | findstr :8000  # On Windows

# Kill the process or change port in docker-compose.dev.yml
# Change "8000:8000" to "8001:8000" (host:container)
```

## Issue 7: Disk Space Issues

**Symptoms:** Containers failing, slow performance

**Diagnostic:**
```bash
# Check Docker disk usage
docker system df

# Check volume sizes
docker volume ls
docker volume inspect trading-system_postgres_data
```

**Fix:**
```bash
# Clean up unused resources
docker system prune -a
docker volume prune
```

## Complete Reset (Nuclear Option)

If all else fails, do a complete reset:

```bash
# Stop everything
docker-compose down -v

# Remove all containers, images, volumes
docker system prune -a --volumes -f

# Remove project-specific volumes
docker volume rm $(docker volume ls -q | grep trading)

# Start fresh
docker-compose up -d

# Wait for initialization
sleep 30

# Check status
docker-compose ps
```

## Verification Commands

After fixing issues, verify everything is working:

```bash
# 1. Check all containers are running
docker-compose ps

# 2. Check PostgreSQL
docker-compose exec postgres pg_isready -U trader -d trading_system

# 3. Check Redis
docker-compose exec redis redis-cli ping

# 4. Check API health
curl http://localhost:8000/health

# 5. Check database tables were created
docker-compose exec postgres psql -U trader -d trading_system -c "\dt raw_data.*"

# 6. View all service logs
docker-compose logs --tail=50
```

## Common Service-Specific Issues

### PostgreSQL

**Check if database exists:**
```bash
docker-compose exec postgres psql -U trader -l
```

**List tables:**
```bash
docker-compose exec postgres psql -U trader -d trading_system -c "\dt"
```

**Check schemas:**
```bash
docker-compose exec postgres psql -U trader -d trading_system -c "\dn"
```

### Redis

**Check connection:**
```bash
docker-compose exec redis redis-cli ping
```

**Check data:**
```bash
docker-compose exec redis redis-cli KEYS '*'
```

### API

**Test endpoint directly:**
```bash
curl http://localhost:8000/
curl http://localhost:8000/health
curl http://localhost:8000/docs  # Should return HTML
```

### Streamlit Dashboard

**Access in browser:**
```
http://localhost:8501
```

**If blank page:** Check browser console for errors

### MLflow

**Access in browser:**
```
http://localhost:5000
```

### Grafana

**Access in browser:**
```
http://localhost:3000
Login: admin / admin (or your GRAFANA_ADMIN_PASSWORD)
```

## Environment Variable Issues

**Check if .env file exists:**
```bash
ls -la .env
```

**Verify environment variables in container:**
```bash
docker-compose exec api env | grep DATABASE_URL
docker-compose exec api env | grep REDIS_URL
```

## Build Issues

**Clear build cache:**
```bash
docker-compose build --no-cache
```

**Rebuild specific service:**
```bash
docker-compose build --no-cache api
docker-compose up -d api
```

## Network Issues

**List Docker networks:**
```bash
docker network ls
```

**Inspect trading network:**
```bash
docker network inspect trading-system_trading_network
```

**Recreate network:**
```bash
docker-compose down
docker network rm trading-system_trading_network
docker-compose up -d
```

## Logs Best Practices

**Follow logs for a specific service:**
```bash
docker-compose logs -f api
```

**View last 100 lines:**
```bash
docker-compose logs --tail=100 api
```

**Save logs to file:**
```bash
docker-compose logs api > api_logs.txt
```

**View logs for all services:**
```bash
docker-compose logs --tail=50 --follow
```

## Performance Issues

**Check resource usage:**
```bash
docker stats
```

**Limit resources in docker-compose.dev.yml:**
```yaml
services:
  postgres:
    deploy:
      resources:
        limits:
          cpus: '2'
          memory: 2G
```

## Still Having Issues?

1. **Check logs carefully:** Most errors have clear messages
2. **Google the error:** Include "docker-compose" in your search
3. **Check Docker version:** Ensure Docker and Docker Compose are up to date
4. **System resources:** Ensure you have enough RAM/disk space
5. **Restart Docker:** Sometimes Docker daemon needs a restart

## Useful Commands Reference

```bash
# Start all services
docker-compose up -d

# Stop all services
docker-compose down

# Restart a service
docker-compose restart <service>

# View logs
docker-compose logs -f <service>

# Execute command in container
docker-compose exec <service> <command>

# Rebuild service
docker-compose build <service>

# Remove volumes
docker-compose down -v

# Check service status
docker-compose ps

# View resource usage
docker stats
```

## Getting Help

If you're still stuck:

1. Run `./scripts/fix_issues.sh`
2. Save logs: `docker-compose logs > all_logs.txt`
3. Check system resources: `docker stats`
4. Create an issue with:
   - Error messages
   - Relevant logs
   - System info (OS, Docker version)
   - What you've tried
