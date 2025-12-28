#!/usr/bin/env python3
"""
Universe Management CLI.

Manage stock universe configuration from the command line.

Commands:
    list-universes              - Show all configured universes
    list-symbols <universe>     - Show symbols in a universe
    sync-to-db <universe>       - Register universe symbols to database
    validate <universe>         - Validate universe configuration
    register-index <index>      - Register index membership in database
"""

import sys
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

import argparse
import logging

from lib.config.universe_manager import UniverseManager
from lib.database import init_database, close_database

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)

logger = logging.getLogger(__name__)


def list_universes(mgr: UniverseManager):
    """List all configured universes."""
    print("\n" + "=" * 80)
    print("CONFIGURED STOCK UNIVERSES")
    print("=" * 80)

    universes = mgr.list_universes()

    for universe in universes:
        name = universe["name"]
        desc = universe["description"]
        enabled = universe["enabled"]
        is_active = universe["is_active"]

        # Status indicators
        status = "✅ ACTIVE" if is_active else "⭕ Inactive"
        enabled_mark = "✓" if enabled else "✗"

        print(f"\n{status} [{enabled_mark}] {name}")
        print(f"    {desc}")

    print("\n" + "=" * 80)
    print(f"Total universes: {len(universes)}")
    print("=" * 80 + "\n")


def list_symbols(mgr: UniverseManager, universe_name: str):
    """List symbols in a universe."""
    try:
        symbols = mgr.get_universe_symbols(universe_name)

        print("\n" + "=" * 80)
        print(f"SYMBOLS IN UNIVERSE: {universe_name}")
        print("=" * 80)

        # Print symbols in columns
        cols = 4
        for i in range(0, len(symbols), cols):
            row_symbols = symbols[i:i+cols]
            print("  ".join(f"{s:12s}" for s in row_symbols))

        print("\n" + "=" * 80)
        print(f"Total symbols: {len(symbols)}")
        print("=" * 80 + "\n")

    except Exception as e:
        logger.error(f"Failed to list symbols: {e}")
        sys.exit(1)


def sync_to_db(mgr: UniverseManager, universe_name: str):
    """Sync universe symbols to database."""
    try:
        print(f"\nSyncing universe '{universe_name}' to database...")

        init_database()
        mgr.register_symbols_to_db(universe_name)

        print(f"✅ Sync complete\n")

    except Exception as e:
        logger.error(f"Failed to sync: {e}")
        sys.exit(1)
    finally:
        close_database()


def validate_universe(mgr: UniverseManager, universe_name: str):
    """Validate universe configuration."""
    try:
        print(f"\nValidating universe '{universe_name}'...")

        results = mgr.validate_universe(universe_name)

        print("\n" + "=" * 80)
        print(f"VALIDATION RESULTS: {universe_name}")
        print("=" * 80)

        print(f"\nSymbol Count: {results['symbol_count']}")
        print(f"Valid: {'✅ YES' if results['valid'] else '❌ NO'}")

        if results.get("warnings"):
            print(f"\n⚠️  Warnings ({len(results['warnings'])}):")
            for warning in results["warnings"]:
                print(f"  - {warning}")

        if results.get("errors"):
            print(f"\n❌ Errors ({len(results['errors'])}):")
            for error in results["errors"]:
                print(f"  - {error}")

        print("\n" + "=" * 80 + "\n")

        if not results["valid"]:
            sys.exit(1)

    except Exception as e:
        logger.error(f"Validation failed: {e}")
        sys.exit(1)


def register_index(mgr: UniverseManager, index_name: str):
    """Register index membership in database."""
    try:
        print(f"\nRegistering index '{index_name}' to database...")

        init_database()
        mgr.register_index_membership(index_name)

        print(f"✅ Index registration complete\n")

    except Exception as e:
        logger.error(f"Failed to register index: {e}")
        sys.exit(1)
    finally:
        close_database()


def main():
    """Main CLI entry point."""
    parser = argparse.ArgumentParser(
        description="Manage stock universes",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # List all configured universes
  python scripts/manage_universe.py list-universes

  # Show symbols in standard trading universe
  python scripts/manage_universe.py list-symbols standard_trading

  # Sync universe to database
  python scripts/manage_universe.py sync-to-db standard_trading

  # Validate universe configuration
  python scripts/manage_universe.py validate standard_trading

  # Register index membership
  python scripts/manage_universe.py register-index nifty50
        """
    )

    parser.add_argument(
        "command",
        choices=["list-universes", "list-symbols", "sync-to-db", "validate", "register-index"],
        help="Command to execute"
    )

    parser.add_argument(
        "target",
        nargs="?",
        help="Universe or index name"
    )

    args = parser.parse_args()

    # Load universe manager
    try:
        mgr = UniverseManager()
    except Exception as e:
        logger.error(f"Failed to load universe manager: {e}")
        sys.exit(1)

    # Execute command
    if args.command == "list-universes":
        list_universes(mgr)

    elif args.command == "list-symbols":
        if not args.target:
            print("Error: universe name required")
            print("Usage: manage_universe.py list-symbols <universe>")
            sys.exit(1)
        list_symbols(mgr, args.target)

    elif args.command == "sync-to-db":
        if not args.target:
            print("Error: universe name required")
            print("Usage: manage_universe.py sync-to-db <universe>")
            sys.exit(1)
        sync_to_db(mgr, args.target)

    elif args.command == "validate":
        if not args.target:
            print("Error: universe name required")
            print("Usage: manage_universe.py validate <universe>")
            sys.exit(1)
        validate_universe(mgr, args.target)

    elif args.command == "register-index":
        if not args.target:
            print("Error: index name required")
            print("Usage: manage_universe.py register-index <index>")
            sys.exit(1)
        register_index(mgr, args.target)


if __name__ == "__main__":
    main()
