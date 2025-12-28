# Scripts Directory Migration Guide

The scripts directory has been reorganized for better clarity and maintainability.

## What Changed

All scripts moved from flat directory to organized structure with 7 subdirectories.

### Before (Old Structure)

```
scripts/
├── quickstart.sh
├── verify_setup.sh
├── fix_issues.sh
├── init_database.py
├── init_db.sql
├── run_migrations.py
├── deploy_flows.sh
├── setup_prefect.sh
├── manage_universe.py
├── train_models.py
├── generate_predictions.py
├── backfill_all_data.py
├── backfill_data.py
├── backfill_cross_asset.py
├── backfill_fundamentals.py
├── backfill_sentiment.py
├── seed_sample_data.py
├── test_data_ingestion.py
├── test_ingestion.py
├── test_pipeline.py
├── test_features.py
├── test_new_features.py
├── test_momentum_backtest.py
├── test_gbdt_backtest.py
├── test_nse_archives.py
├── test_nse_data.py
├── test_yahoo_data.py
└── monitoring_queries.sql
```

### After (New Structure)

```
scripts/
├── README.md                          # NEW - Master documentation
├── MIGRATION_GUIDE.md                 # NEW - This file
│
├── init_db.sql                        # Kept at root (backward compatibility)
├── manage_universe.py                 # Kept at root (frequently used)
│
├── setup/                             # NEW - Setup & initialization
│   ├── quickstart.sh
│   ├── verify_setup.sh
│   ├── fix_issues.sh
│   ├── init_database.py
│   └── run_migrations.py
│
├── production/                        # NEW - Daily operations
│   ├── deploy_flows.sh
│   ├── train_models.py
│   └── generate_predictions.py
│
├── backfill/                          # NEW - Data backfilling
│   ├── README.md                      # NEW - Backfill documentation
│   ├── backfill_all_data.py
│   ├── backfill_data.py
│   ├── backfill_cross_asset.py
│   ├── backfill_fundamentals.py
│   ├── backfill_sentiment.py
│   └── seed_sample_data.py
│
├── tests/                             # NEW - Testing & validation
│   ├── README.md                      # NEW - Testing documentation
│   ├── integration/
│   │   ├── test_data_ingestion.py
│   │   ├── test_ingestion.py
│   │   └── test_pipeline.py
│   ├── features/
│   │   ├── test_features.py
│   │   └── test_new_features.py
│   ├── strategies/
│   │   ├── test_momentum_backtest.py
│   │   └── test_gbdt_backtest.py
│   └── data_sources/
│       └── test_nse_archives.py
│
├── monitoring/                        # NEW - Monitoring queries
│   └── queries.sql                    # Renamed from monitoring_queries.sql
│
└── archive/                           # NEW - Deprecated scripts
    ├── setup_prefect.sh               # Use deploy_flows.sh instead
    ├── test_nse_data.py               # Use test_nse_archives.py instead
    └── test_yahoo_data.py             # No longer needed
```

## Path Changes

### Setup Scripts

| Old Path | New Path | Status |
|----------|----------|--------|
| `scripts/quickstart.sh` | `scripts/setup/quickstart.sh` | ✅ Moved |
| `scripts/verify_setup.sh` | `scripts/setup/verify_setup.sh` | ✅ Moved |
| `scripts/fix_issues.sh` | `scripts/setup/fix_issues.sh` | ✅ Moved |
| `scripts/init_database.py` | `scripts/setup/init_database.py` | ✅ Moved |
| `scripts/init_db.sql` | `scripts/init_db.sql` | ⭕ Kept at root |
| `scripts/run_migrations.py` | `scripts/setup/run_migrations.py` | ✅ Moved |

### Production Scripts

| Old Path | New Path | Status |
|----------|----------|--------|
| `scripts/deploy_flows.sh` | `scripts/production/deploy_flows.sh` | ✅ Moved |
| `scripts/manage_universe.py` | `scripts/manage_universe.py` | ⭕ Kept at root |
| `scripts/train_models.py` | `scripts/production/train_models.py` | ✅ Moved |
| `scripts/generate_predictions.py` | `scripts/production/generate_predictions.py` | ✅ Moved |

### Backfill Scripts

| Old Path | New Path | Status |
|----------|----------|--------|
| `scripts/backfill_all_data.py` | `scripts/backfill/backfill_all_data.py` | ✅ Moved |
| `scripts/backfill_data.py` | `scripts/backfill/backfill_data.py` | ✅ Moved |
| `scripts/backfill_cross_asset.py` | `scripts/backfill/backfill_cross_asset.py` | ✅ Moved |
| `scripts/backfill_fundamentals.py` | `scripts/backfill/backfill_fundamentals.py` | ✅ Moved |
| `scripts/backfill_sentiment.py` | `scripts/backfill/backfill_sentiment.py` | ✅ Moved |
| `scripts/seed_sample_data.py` | `scripts/backfill/seed_sample_data.py` | ✅ Moved |

### Test Scripts

| Old Path | New Path | Status |
|----------|----------|--------|
| `scripts/test_data_ingestion.py` | `scripts/tests/integration/test_data_ingestion.py` | ✅ Moved |
| `scripts/test_ingestion.py` | `scripts/tests/integration/test_ingestion.py` | ✅ Moved |
| `scripts/test_pipeline.py` | `scripts/tests/integration/test_pipeline.py` | ✅ Moved |
| `scripts/test_features.py` | `scripts/tests/features/test_features.py` | ✅ Moved |
| `scripts/test_new_features.py` | `scripts/tests/features/test_new_features.py` | ✅ Moved |
| `scripts/test_momentum_backtest.py` | `scripts/tests/strategies/test_momentum_backtest.py` | ✅ Moved |
| `scripts/test_gbdt_backtest.py` | `scripts/tests/strategies/test_gbdt_backtest.py` | ✅ Moved |
| `scripts/test_nse_archives.py` | `scripts/tests/data_sources/test_nse_archives.py` | ✅ Moved |

### Monitoring Scripts

| Old Path | New Path | Status |
|----------|----------|--------|
| `scripts/monitoring_queries.sql` | `scripts/monitoring/queries.sql` | ✅ Moved & Renamed |

### Archived Scripts

| Old Path | New Path | Reason |
|----------|----------|--------|
| `scripts/setup_prefect.sh` | `scripts/archive/setup_prefect.sh` | Use `deploy_flows.sh` instead |
| `scripts/test_nse_data.py` | `scripts/archive/test_nse_data.py` | Use `test_nse_archives.py` instead |
| `scripts/test_yahoo_data.py` | `scripts/archive/test_yahoo_data.py` | No longer needed |

## Quick Find

Need to find a script? Use this quick reference:

### "I need to..."

**Initialize the database** → `scripts/setup/init_database.py`

**Set up the development environment** → `scripts/setup/quickstart.sh`

**Verify system is working** → `scripts/setup/verify_setup.sh`

**Fix common issues** → `scripts/setup/fix_issues.sh`

**Run database migrations** → `scripts/setup/run_migrations.py`

**Backfill all historical data** → `scripts/backfill/backfill_all_data.py`

**Backfill only equity data** → `scripts/backfill/backfill_data.py`

**Load cross-asset indicators** → `scripts/backfill/backfill_cross_asset.py`

**Load fundamental metrics** → `scripts/backfill/backfill_fundamentals.py`

**Load sentiment data** → `scripts/backfill/backfill_sentiment.py`

**Generate test data** → `scripts/backfill/seed_sample_data.py`

**Deploy Prefect workflows** → `scripts/production/deploy_flows.sh`

**Manage stock universe** → `scripts/manage_universe.py`

**Train ML models** → `scripts/production/train_models.py`

**Generate predictions** → `scripts/production/generate_predictions.py`

**Test data ingestion** → `scripts/tests/integration/test_data_ingestion.py`

**Test data sources** → `scripts/tests/integration/test_ingestion.py`

**Test entire pipeline** → `scripts/tests/integration/test_pipeline.py`

**Test features** → `scripts/tests/features/test_features.py`

**Test new features** → `scripts/tests/features/test_new_features.py`

**Backtest momentum strategy** → `scripts/tests/strategies/test_momentum_backtest.py`

**Backtest GBDT strategy** → `scripts/tests/strategies/test_gbdt_backtest.py`

**Test NSE data source** → `scripts/tests/data_sources/test_nse_archives.py`

**Run monitoring queries** → `scripts/monitoring/queries.sql`

## Backward Compatibility

### Files Kept at Root

These commonly-used scripts remain at the root for convenience:

1. **`scripts/init_db.sql`**
   - Core schema definition
   - Referenced by many other scripts
   - Keeping at root avoids breaking references

2. **`scripts/manage_universe.py`**
   - Frequently used CLI tool
   - Convenient to keep at root for quick access

### Symbolic Links (Optional)

If you have automation that references old paths, you can create symbolic links:

```bash
# Create symlink for old path to new location
ln -s setup/quickstart.sh scripts/quickstart.sh
ln -s production/train_models.py scripts/train_models.py
ln -s backfill/backfill_all_data.py scripts/backfill_all_data.py
```

**Note**: It's better to update scripts to use new paths rather than rely on symlinks.

## Updating Your Scripts

### Shell Scripts

If you have shell scripts that reference old paths:

**Old**:
```bash
#!/bin/bash
docker exec trading_worker python scripts/backfill_all_data.py
docker exec trading_worker python scripts/train_models.py
```

**New**:
```bash
#!/bin/bash
docker exec trading_worker python scripts/backfill/backfill_all_data.py
docker exec trading_worker python scripts/production/train_models.py
```

### Docker Compose

If you have docker-compose.yml entries referencing scripts:

**Old**:
```yaml
command: python scripts/generate_predictions.py
```

**New**:
```yaml
command: python scripts/production/generate_predictions.py
```

### Prefect Flows

If you have Prefect flows referencing scripts:

**Old**:
```python
@task
def run_backfill():
    subprocess.run(["python", "scripts/backfill_all_data.py"])
```

**New**:
```python
@task
def run_backfill():
    subprocess.run(["python", "scripts/backfill/backfill_all_data.py"])
```

### Documentation

If you have documentation referencing scripts:

**Old**:
```markdown
Run backfill: `python scripts/backfill_all_data.py`
```

**New**:
```markdown
Run backfill: `python scripts/backfill/backfill_all_data.py`
```

## Migration Checklist

Use this checklist to update your references:

- [ ] Update shell scripts (`.sh` files)
- [ ] Update documentation (`.md` files)
- [ ] Update docker-compose.yml commands
- [ ] Update Prefect flows
- [ ] Update CI/CD pipelines
- [ ] Update cron jobs (if any)
- [ ] Update aliases or shortcuts
- [ ] Test updated scripts work correctly

## Search & Replace

### Find All References

```bash
# Find all references to old script paths
grep -r "scripts/backfill_all_data.py" .
grep -r "scripts/train_models.py" .
grep -r "scripts/test_features.py" .
```

### Batch Update (Linux/Mac)

```bash
# Update all markdown files
find . -name "*.md" -type f -exec sed -i 's|scripts/backfill_all_data.py|scripts/backfill/backfill_all_data.py|g' {} +
find . -name "*.md" -type f -exec sed -i 's|scripts/train_models.py|scripts/production/train_models.py|g' {} +
```

## Testing After Migration

After updating your references, test that everything still works:

```bash
# 1. Test setup scripts
bash scripts/setup/quickstart.sh

# 2. Test backfill
docker exec trading_worker python scripts/backfill/backfill_all_data.py

# 3. Test features
docker exec trading_worker python scripts/tests/features/test_features.py

# 4. Test production scripts
docker exec trading_worker python scripts/production/train_models.py
```

## Rollback Plan

If you encounter issues, you can temporarily rollback by creating symlinks:

```bash
# Create symlinks for all moved scripts
cd /home/psharma/trading-system/scripts

# Setup scripts
ln -s setup/quickstart.sh quickstart.sh
ln -s setup/verify_setup.sh verify_setup.sh
ln -s setup/fix_issues.sh fix_issues.sh
ln -s setup/init_database.py init_database.py
ln -s setup/run_migrations.py run_migrations.py

# Production scripts
ln -s production/deploy_flows.sh deploy_flows.sh
ln -s production/train_models.py train_models.py
ln -s production/generate_predictions.py generate_predictions.py

# Backfill scripts
ln -s backfill/backfill_all_data.py backfill_all_data.py
ln -s backfill/backfill_data.py backfill_data.py
ln -s backfill/backfill_cross_asset.py backfill_cross_asset.py
ln -s backfill/backfill_fundamentals.py backfill_fundamentals.py
ln -s backfill/backfill_sentiment.py backfill_sentiment.py
ln -s backfill/seed_sample_data.py seed_sample_data.py

# Test scripts
ln -s tests/integration/test_data_ingestion.py test_data_ingestion.py
ln -s tests/integration/test_ingestion.py test_ingestion.py
ln -s tests/integration/test_pipeline.py test_pipeline.py
ln -s tests/features/test_features.py test_features.py
ln -s tests/features/test_new_features.py test_new_features.py
ln -s tests/strategies/test_momentum_backtest.py test_momentum_backtest.py
ln -s tests/strategies/test_gbdt_backtest.py test_gbdt_backtest.py
ln -s tests/data_sources/test_nse_archives.py test_nse_archives.py

# Monitoring
ln -s monitoring/queries.sql monitoring_queries.sql
```

**Warning**: This is a temporary workaround. Update your scripts to use new paths instead.

## Benefits of New Structure

1. **Clear Organization**: Scripts grouped by purpose
2. **Easy to Find**: Logical hierarchy makes scripts discoverable
3. **Better Documentation**: README files in each category
4. **Reduced Clutter**: Root directory only has essential files
5. **Scalability**: Easy to add new scripts to appropriate categories
6. **Maintenance**: Deprecated scripts clearly marked in archive/

## Need Help?

1. Check [scripts/README.md](README.md) for complete documentation
2. Check category-specific READMEs:
   - [scripts/backfill/README.md](backfill/README.md)
   - [scripts/tests/README.md](tests/README.md)
3. Use "Quick Find" section above to locate scripts
4. Check archived scripts if you're looking for deprecated functionality

## Summary

- **25 scripts moved** to organized subdirectories
- **3 scripts archived** (deprecated functionality)
- **2 scripts kept at root** (backward compatibility)
- **4 new documentation files** created
- **No functionality removed** (archived scripts still available)
- **All paths updated** in documentation

The reorganization improves maintainability without removing any functionality. Update your references using the path changes table above, and consult the README files for detailed documentation.
