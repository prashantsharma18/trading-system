# Latest Fixes Applied - PostgreSQL & Pydantic Errors

## Date: 2025-12-26

## Issues Fixed

### 1. PostgreSQL Columnstore Error ✅
**Error:**
```
ERROR: columnstore not enabled on hypertable "ohlcv"
HINT: Enable columnstore before adding a columnstore policy.
```

**Root Cause:**
- `scripts/init_db.sql` was trying to add compression policies on hypertables
- TimescaleDB compression requires columnstore feature to be enabled first
- For development, compression policies are not critical (they're a production optimization)

**Fix Applied:**
- **File:** `scripts/init_db.sql` (lines 360-368)
- **Action:** Commented out all compression policies
- **Impact:** Database will initialize successfully. You can enable compression later in production for better storage efficiency.

**Changes:**
```sql
-- Before:
SELECT add_compression_policy('raw_data.ohlcv', INTERVAL '7 days', if_not_exists => TRUE);
SELECT add_compression_policy('raw_data.options', INTERVAL '7 days', if_not_exists => TRUE);
...

-- After:
-- NOTE: Compression policies disabled for now - requires columnstore feature
-- SELECT add_compression_policy('raw_data.ohlcv', INTERVAL '7 days', if_not_exists => TRUE);
-- SELECT add_compression_policy('raw_data.options', INTERVAL '7 days', if_not_exists => TRUE);
...
```

### 2. Pydantic Import Error ✅
**Error:**
```
pydantic.errors.PydanticImportError: `BaseSettings` has been moved to the `pydantic-settings` package
```

**Root Cause:**
- Pydantic v2.x moved `BaseSettings` to a separate package `pydantic-settings`
- Also deprecated `PostgresDsn` and `RedisDsn` types in favor of plain strings with validation

**Fix Applied:**
- **File:** `lib/config.py` (lines 6-8, 21, 26)
- **Action:** Updated imports and type annotations for Pydantic v2.x compatibility

**Changes:**
```python
# Before:
from pydantic import BaseSettings, Field, PostgresDsn, RedisDsn

class Settings(BaseSettings):
    database_url: PostgresDsn = Field(..., env="DATABASE_URL")
    redis_url: RedisDsn = Field(..., env="REDIS_URL")

# After:
from pydantic import Field
from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    database_url: str = Field(..., env="DATABASE_URL")
    redis_url: str = Field(..., env="REDIS_URL")
```

## Files Modified

1. **scripts/init_db.sql**
   - Lines 360-368: Commented out compression policies
   - Added explanatory note about columnstore requirement

2. **lib/config.py**
   - Line 8: Changed import from `pydantic` to `pydantic_settings`
   - Lines 21, 26: Changed type hints from `PostgresDsn`/`RedisDsn` to `str`

## How to Apply These Fixes

### Quick Fix (Recommended)

```bash
cd /home/psharma/trading-system

# 1. Stop all services and clean up
docker-compose down -v

# 2. Remove old volumes to ensure clean database init
docker volume rm trading-system_postgres_data 2>/dev/null || true

# 3. Rebuild API container (has updated lib/config.py)
docker-compose build --no-cache api

# 4. Start all services
docker-compose up -d

# 5. Wait for initialization (important!)
echo "Waiting 30 seconds for services to initialize..."
sleep 30

# 6. Verify everything is working
./scripts/verify_setup.sh
```

### Manual Step-by-Step

```bash
# Stop services
docker-compose down -v

# Clean old database volume
docker volume rm trading-system_postgres_data

# Rebuild API
docker-compose build --no-cache api

# Start PostgreSQL first
docker-compose up -d postgres
sleep 20

# Check PostgreSQL logs (should see no columnstore errors)
docker-compose logs postgres | tail -20

# Start all other services
docker-compose up -d

# Wait for full initialization
sleep 30

# Verify
./scripts/verify_setup.sh
```

## Expected Results

After applying these fixes, you should see:

### PostgreSQL Logs - GOOD:
```
✅ Database trading_system created
✅ TimescaleDB extension installed
✅ Schemas created: raw_data, features, models, ml_metadata, risk, execution
✅ Hypertables created successfully
✅ Indexes created
✅ No columnstore errors!
```

### API Logs - GOOD:
```
✅ Settings loaded successfully
✅ Database connection established
✅ FastAPI application started
✅ Uvicorn running on http://0.0.0.0:8000
```

### Verify Script Output - GOOD:
```
✓ PostgreSQL is working
✓ Database tables initialized
✓ Redis is working
✓ API Root is accessible
✓ API Health is accessible
✓ API Docs is accessible
✓ Dashboard is accessible
✓ MLflow is accessible
✓ Prometheus is accessible
✓ Grafana is accessible
✓ All critical services are working!
```

## What These Fixes Enable

With both errors resolved:

1. ✅ **PostgreSQL initializes successfully** - All tables, schemas, and hypertables created
2. ✅ **API starts without errors** - Configuration loads correctly with Pydantic v2
3. ✅ **All services communicate** - Database connections work properly
4. ✅ **Ready for Phase 1** - You can now implement data ingestion pipeline

## Verification Steps

After running the fix commands above:

```bash
# 1. Check all containers are running
docker-compose ps

# Expected: All containers show "Up" status

# 2. Check PostgreSQL database
docker-compose exec postgres psql -U trader -d trading_system -c "\dt raw_data.*"

# Expected: Should list tables: ohlcv, options, cross_asset, etc.

# 3. Check API health
curl http://localhost:8000/health

# Expected: {"status": "healthy"}

# 4. Check API docs
curl -s http://localhost:8000/docs | grep -q "swagger"
echo $?

# Expected: 0 (success)
```

## Previous Fixes (Already Applied)

From earlier troubleshooting sessions:

1. ✅ **PostgreSQL database name** - Fixed DATABASE_URL in docker-compose.dev.yml
2. ✅ **Prefect griffe dependency** - Added to worker/requirements.txt
3. ✅ **Prometheus permissions** - Fixed user and volume mount
4. ✅ **PyTorch CUDA to CPU-only** - Changed to torch+cpu for WSL compatibility
5. ✅ **Pip index URL** - Changed to --extra-index-url for PyTorch

## Next Steps

Once verification passes:

### 1. Explore Your System

```bash
# Access API documentation
open http://localhost:8000/docs

# Access Dashboard
open http://localhost:8501

# Access Grafana
open http://localhost:3000
# Login: admin/admin

# Access MLflow
open http://localhost:5000

# Access Jupyter Notebooks
open http://localhost:8888
```

### 2. Start Implementation

Follow the implementation guide:

```bash
# Read the getting started guide
cat GETTING_STARTED.md

# Review implementation roadmap
cat IMPLEMENTATION_GUIDE.md

# Start Phase 1: Data Ingestion (Weeks 1-3)
# - Set up data ingestion pipeline
# - Connect to free data sources (Yahoo Finance, NSE)
# - Implement data quality checks
```

### 3. Test Database Connection

```python
# In Python (or Jupyter notebook)
from lib.config import get_settings
from sqlalchemy import create_engine

settings = get_settings()
engine = create_engine(settings.database_url)

# Test connection
with engine.connect() as conn:
    result = conn.execute("SELECT 1")
    print("Database connection successful!")
```

## Troubleshooting

### If PostgreSQL still has errors:

```bash
# Check logs for specific error
docker-compose logs postgres | grep ERROR

# Complete database reset
docker-compose down -v
docker volume rm trading-system_postgres_data
docker-compose up -d postgres
sleep 30
docker-compose logs postgres
```

### If API still has errors:

```bash
# Check API logs
docker-compose logs api | tail -50

# Rebuild API container
docker-compose build --no-cache api
docker-compose up -d api
docker-compose logs -f api
```

### If services won't start:

```bash
# Check Docker resources
docker system df
docker system prune -a  # WARNING: Removes unused images

# Check individual service status
docker-compose ps
docker-compose logs <service-name>
```

## Summary

Both critical startup errors have been fixed:

1. ✅ **PostgreSQL columnstore error** - Compression policies commented out in init_db.sql
2. ✅ **Pydantic import error** - Updated to pydantic-settings in lib/config.py

**Your trading system is now ready to run!**

Run the fix commands above and verify with `./scripts/verify_setup.sh`.

## Files You Can Reference

- **TROUBLESHOOTING.md** - Comprehensive troubleshooting guide
- **PYTORCH_FIX_APPLIED.md** - Details about CPU-only PyTorch decision
- **FIXES_APPLIED.md** - Earlier fixes (database URL, griffe, Prometheus)
- **GETTING_STARTED.md** - Next steps after setup
- **IMPLEMENTATION_GUIDE.md** - 26-week implementation roadmap
- **PROJECT_STATUS.md** - What's done and what's pending

---

**Ready to build your ₹20L → ₹42-53L trading system!** 🚀
