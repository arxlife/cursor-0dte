"""One-shot signal diagnostic using live Alpaca data."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from rich.console import Console

from src.config import load_settings
from src.execution.alpaca_client import AlpacaGateway
from src.indicators import enrich_bars
from src.strategies import (
    BollingerReversionStrategy,
    BreakoutStrategy,
    EmaMomentumStrategy,
    RsiExtremeStrategy,
    VwapBounceStrategy,
)

console = Console()


def main() -> None:
    config, creds = load_settings(ROOT)
    gateway = AlpacaGateway(creds, config)
    bars = gateway.fetch_intraday_bars(config.symbol)

    if bars.empty:
        console.print("[yellow]No intraday bars for today (market may be closed).[/yellow]")
        console.print(f"Latest SPY snapshot: ${gateway.get_spot_price(config.symbol):.2f}")
        return

    enriched = enrich_bars(bars, config)
    row = enriched.iloc[-1]
    console.print(f"SPY close: ${row['close']:.2f} | VWAP: ${row['vwap']:.2f} | RSI: {row['rsi']:.1f}")

    strategies = [
        VwapBounceStrategy(),
        EmaMomentumStrategy(),
        BollingerReversionStrategy(),
        BreakoutStrategy(config.volume_surge_multiplier),
        RsiExtremeStrategy(config.rsi_oversold, config.rsi_overbought),
    ]
    for strategy in strategies:
        signal = strategy.evaluate(enriched)
        color = "green" if signal.direction.value == "call" else "red" if signal.direction.value == "put" else "dim"
        console.print(
            f"[{color}]{strategy.name:20}[/{color}] "
            f"{signal.direction.value:4} strength={signal.strength:.2f} — {signal.reason}"
        )


if __name__ == "__main__":
    main()
