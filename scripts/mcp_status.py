"""Print a quick account + position snapshot via Alpaca SDK (mirrors MCP tools)."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from rich.console import Console
from rich.table import Table

from src.config import load_settings
from src.execution.alpaca_client import AlpacaGateway

console = Console()


def main() -> None:
    config, creds = load_settings(ROOT)
    gateway = AlpacaGateway(creds, config)
    account = gateway.trading.get_account()
    clock = gateway.trading.get_clock()

    table = Table(title="Alpaca Account (MCP-compatible view)")
    table.add_column("Field")
    table.add_column("Value")
    table.add_row("Status", str(account.status))
    table.add_row("Equity", f"${float(account.equity):,.2f}")
    table.add_row("Buying power", f"${float(account.buying_power):,.2f}")
    table.add_row("Options level", str(account.options_approved_level))
    table.add_row("Market open", str(clock.is_open))
    table.add_row("Next open", str(clock.next_open))
    table.add_row("Next close", str(clock.next_close))
    console.print(table)

    positions = gateway.get_open_option_positions()
    if positions:
        pt = Table(title="Open option positions")
        pt.add_column("Symbol")
        pt.add_column("Qty")
        pt.add_column("Entry")
        for pos in positions:
            pt.add_row(
                pos["symbol"],
                str(pos.get("qty")),
                str(pos.get("avg_entry_price", "")),
            )
        console.print(pt)
    else:
        console.print("[dim]No open option positions[/dim]")


if __name__ == "__main__":
    main()
