"""
Universe Manager - Stock Universe Configuration Management.

Manages stock universe selection from YAML configuration file.
Supports multiple indices, custom symbol lists, and filtering.
"""

import os
import logging
import yaml
from typing import List, Dict, Optional, Set
from pathlib import Path

from lib.data_sources.nse_data_fetcher import NSEDataFetcher
from lib.database import db, text

logger = logging.getLogger(__name__)


class UniverseManager:
    """
    Manage stock universe configuration and selection.

    Features:
    - Load symbols from multiple NSE indices
    - Support custom symbol lists
    - Apply exclusions/inclusions
    - Cache results for performance
    - Sync to database registry
    """

    def __init__(self, config_path: str = "config/universe_config.yaml"):
        """
        Load universe configuration from YAML.

        Args:
            config_path: Path to universe config file
        """
        self.config_path = config_path
        self.config = self._load_config()
        self.nse_fetcher = NSEDataFetcher()
        self.active_universe = self.config.get("active_universe", "standard_trading")

        logger.info(f"Universe Manager initialized (active: {self.active_universe})")

    def _load_config(self) -> Dict:
        """Load and validate YAML configuration."""
        try:
            with open(self.config_path) as f:
                config = yaml.safe_load(f)

            # Validate required sections
            if "universes" not in config:
                raise ValueError("Config missing 'universes' section")

            logger.debug(f"Loaded config from {self.config_path}")
            return config

        except FileNotFoundError:
            logger.error(f"Universe config not found: {self.config_path}")
            raise
        except yaml.YAMLError as e:
            logger.error(f"Invalid YAML in {self.config_path}: {e}")
            raise

    def list_universes(self) -> List[Dict[str, str]]:
        """
        List all configured universes.

        Returns:
            List of dicts with universe metadata
        """
        universes = []

        for name, config in self.config["universes"].items():
            universes.append({
                "name": name,
                "description": config.get("description", ""),
                "enabled": config.get("enabled", False),
                "is_active": (name == self.active_universe)
            })

        return universes

    def get_universe_symbols(self, universe_name: Optional[str] = None) -> List[str]:
        """
        Get all symbols for specified universe.

        Args:
            universe_name: Universe name (uses active if None)

        Returns:
            List of stock symbols (e.g., ['RELIANCE', 'TCS', 'INFY'])
        """
        if universe_name is None:
            universe_name = self.active_universe

        universe_config = self.config["universes"].get(universe_name)

        if not universe_config:
            raise ValueError(f"Universe '{universe_name}' not found in config")

        if not universe_config.get("enabled", False):
            logger.warning(f"Universe '{universe_name}' is disabled")

        symbols: Set[str] = set()

        # Option 1: Load from indices
        if "indices" in universe_config:
            for index_name in universe_config["indices"]:
                try:
                    index_symbols = self._fetch_index_symbols(index_name)
                    symbols.update(index_symbols)
                    logger.debug(f"Added {len(index_symbols)} symbols from {index_name}")
                except Exception as e:
                    logger.error(f"Failed to fetch {index_name}: {e}")

        # Option 2: Load explicit symbol list
        if "symbols" in universe_config:
            explicit_symbols = universe_config["symbols"]
            symbols.update(explicit_symbols)
            logger.debug(f"Added {len(explicit_symbols)} explicit symbols")

        # Add custom additions
        if "custom_additions" in universe_config:
            additions = universe_config["custom_additions"]
            symbols.update(additions)
            logger.debug(f"Added {len(additions)} custom symbols")

        # Remove exclusions
        if "exclusions" in universe_config:
            exclusions = set(universe_config["exclusions"])
            symbols -= exclusions
            logger.debug(f"Excluded {len(exclusions)} symbols")

        # Sort and return
        sorted_symbols = sorted(list(symbols))

        logger.info(f"Universe '{universe_name}': {len(sorted_symbols)} symbols")

        return sorted_symbols

    def _fetch_index_symbols(self, index_name: str) -> List[str]:
        """
        Fetch symbols for a specific index.

        Args:
            index_name: Index identifier from config

        Returns:
            List of symbols
        """
        # Map index name to fetcher method
        fetcher_map = {
            "nifty50": self.nse_fetcher.get_nifty50_symbols,
            "nifty100": self.nse_fetcher.get_nifty100_symbols,
            "nifty200": self.nse_fetcher.get_nifty200_symbols,
            "nifty500": self.nse_fetcher.get_nifty500_symbols,
            "nifty_next_50": self.nse_fetcher.get_nifty_next_50_symbols,
            "nifty_midcap_150": self.nse_fetcher.get_nifty_midcap_150_symbols,
            "nifty_smallcap_250": self.nse_fetcher.get_nifty_smallcap_250_symbols,
            "nifty_bank": self.nse_fetcher.get_nifty_bank_symbols,
            "nifty_it": self.nse_fetcher.get_nifty_it_symbols,
            "nifty_pharma": self.nse_fetcher.get_nifty_pharma_symbols,
            "nifty_auto": self.nse_fetcher.get_nifty_auto_symbols,
            "nifty_fmcg": self.nse_fetcher.get_nifty_fmcg_symbols,
            "nifty_energy": self.nse_fetcher.get_nifty_energy_symbols,
            "nifty_metal": self.nse_fetcher.get_nifty_metal_symbols,
        }

        fetcher_func = fetcher_map.get(index_name)

        if not fetcher_func:
            raise ValueError(f"Unknown index: {index_name}")

        return fetcher_func()

    def register_symbols_to_db(self, universe_name: Optional[str] = None):
        """
        Register all symbols in universe to database symbol registry.

        Updates market_data.symbols and market_data.index_members tables.

        Args:
            universe_name: Universe name (uses active if None)
        """
        symbols = self.get_universe_symbols(universe_name)

        logger.info(f"Registering {len(symbols)} symbols to database...")

        with db.get_session() as session:
            for symbol in symbols:
                # Insert or update symbol with default values for NOT NULL fields
                session.execute(text("""
                    INSERT INTO market_data.symbols
                        (symbol, instrument_type, exchange, is_active)
                    VALUES
                        (:symbol, 'equity', 'NSE', TRUE)
                    ON CONFLICT (symbol) DO UPDATE
                    SET is_active = TRUE, updated_at = NOW()
                """), {"symbol": symbol})

            session.commit()

        logger.info(f"✅ Registered {len(symbols)} symbols to database")

    def register_index_membership(self, index_name: str):
        """
        Register index membership in database.

        Args:
            index_name: Index identifier
        """
        symbols = self._fetch_index_symbols(index_name)

        logger.info(f"Registering {len(symbols)} symbols to {index_name}...")

        with db.get_session() as session:
            for i, symbol in enumerate(symbols, 1):
                # First ensure symbol exists in symbols table
                session.execute(text("""
                    INSERT INTO market_data.symbols (symbol, is_active)
                    VALUES (:symbol, TRUE)
                    ON CONFLICT (symbol) DO NOTHING
                """), {"symbol": symbol})

                # Then register index membership
                session.execute(text("""
                    INSERT INTO market_data.index_members
                        (index_name, symbol, rank_in_index, member_since)
                    VALUES
                        (:index_name, :symbol, :rank, CURRENT_DATE)
                    ON CONFLICT (index_name, symbol) DO UPDATE
                    SET rank_in_index = :rank, updated_at = NOW()
                """), {
                    "index_name": index_name.upper(),
                    "symbol": symbol,
                    "rank": i
                })

            session.commit()

        logger.info(f"✅ Registered {len(symbols)} symbols to index {index_name}")

    def get_symbols_by_sector(self, sector: str) -> List[str]:
        """
        Get all symbols in a sector.

        Args:
            sector: Sector name

        Returns:
            List of symbols
        """
        with db.get_session() as session:
            result = session.execute(text("""
                SELECT symbol FROM market_data.symbols
                WHERE sector = :sector AND is_active = TRUE
                ORDER BY symbol
            """), {"sector": sector})

            return [row[0] for row in result]

    def get_symbols_by_market_cap(self, tier: str) -> List[str]:
        """
        Get symbols by market cap tier.

        Args:
            tier: Market cap tier ('large_cap', 'mid_cap', 'small_cap')

        Returns:
            List of symbols
        """
        with db.get_session() as session:
            result = session.execute(text("""
                SELECT symbol FROM market_data.symbols
                WHERE market_cap_tier = :tier AND is_active = TRUE
                ORDER BY symbol
            """), {"tier": tier})

            return [row[0] for row in result]

    def get_index_members(self, index_name: str) -> List[str]:
        """
        Get current members of an index from database.

        Args:
            index_name: Index name

        Returns:
            List of symbols
        """
        with db.get_session() as session:
            result = session.execute(text("""
                SELECT symbol FROM market_data.index_members
                WHERE index_name = :index_name
                  AND removed_date IS NULL
                ORDER BY rank_in_index
            """), {"index_name": index_name.upper()})

            return [row[0] for row in result]

    def validate_universe(self, universe_name: str) -> Dict[str, any]:
        """
        Validate universe configuration and check data availability.

        Args:
            universe_name: Universe to validate

        Returns:
            Validation results dict
        """
        results = {
            "universe": universe_name,
            "valid": True,
            "warnings": [],
            "errors": [],
            "symbol_count": 0
        }

        try:
            symbols = self.get_universe_symbols(universe_name)
            results["symbol_count"] = len(symbols)

            if len(symbols) == 0:
                results["errors"].append("No symbols found in universe")
                results["valid"] = False

            # Check expected counts
            universe_config = self.config["universes"][universe_name]

            if "indices" in universe_config:
                index_registry = self.config.get("index_registry", {})

                for index_name in universe_config["indices"]:
                    if index_name in index_registry:
                        expected = index_registry[index_name].get("expected_count", 0)

                        if expected > 0:
                            index_symbols = self._fetch_index_symbols(index_name)
                            actual = len(index_symbols)

                            if actual < expected * 0.8:  # Allow 20% deviation
                                results["warnings"].append(
                                    f"{index_name}: expected ~{expected} symbols, got {actual}"
                                )

        except Exception as e:
            results["valid"] = False
            results["errors"].append(str(e))

        return results
