from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.config import load_settings
from src.execution.alpaca_client import AlpacaGateway
from src.execution.engine import TradingEngine


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="0DTE SPY options scalping engine")
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Evaluate signals and simulate trades without placing orders",
    )
    parser.add_argument(
        "--once",
        action="store_true",
        help="Run a single evaluation cycle (useful for testing)",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Evaluate signals even when the market is closed (dry-run recommended)",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    config, creds = load_settings(ROOT)
    if args.dry_run:
        config.dry_run = True

    gateway = AlpacaGateway(creds, config)
    engine = TradingEngine(gateway, config, force=args.force)

    if args.once:
        engine.run_once()
    else:
        engine.run()


if __name__ == "__main__":
    main()
