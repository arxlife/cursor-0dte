from __future__ import annotations

import argparse
import os
import sys
import threading
from pathlib import Path

import uvicorn

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.config import load_settings
from src.dashboard.server import create_app
from src.dashboard.state import DashboardState
from src.execution.alpaca_client import AlpacaGateway
from src.execution.engine import TradingEngine


def _env_bool(name: str, default: bool = False) -> bool:
    value = os.getenv(name)
    if value is None:
        return default
    return value.lower() in {"1", "true", "yes", "on"}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run 0DTE engine with live web dashboard")
    parser.add_argument("--dry-run", action="store_true", help="Simulate trades only")
    parser.add_argument("--force", action="store_true", help="Evaluate when market closed")
    parser.add_argument(
        "--host",
        default=os.getenv("DASHBOARD_HOST", "127.0.0.1"),
        help="Dashboard bind host (use 0.0.0.0 in Docker)",
    )
    parser.add_argument(
        "--port",
        type=int,
        default=int(os.getenv("DASHBOARD_PORT", "8787")),
        help="Dashboard port",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    config, creds = load_settings(ROOT)

    dry_run = args.dry_run or _env_bool("DRY_RUN")
    force = args.force or _env_bool("ENGINE_FORCE")

    if dry_run:
        config.dry_run = True

    dashboard = DashboardState()
    gateway = AlpacaGateway(creds, config)
    engine = TradingEngine(gateway, config, force=force, dashboard=dashboard)

    thread = threading.Thread(target=engine.run, daemon=True, name="trading-engine")
    thread.start()

    app = create_app(dashboard)
    print(f"Dashboard: http://{args.host}:{args.port}")
    uvicorn.run(app, host=args.host, port=args.port, log_level="warning")


if __name__ == "__main__":
    main()
