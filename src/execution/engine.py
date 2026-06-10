from __future__ import annotations

import time
import uuid
from datetime import datetime
from zoneinfo import ZoneInfo

from rich.console import Console
from rich.table import Table

from src.config import EngineConfig
from src.dashboard.state import (
    DashboardState,
    MarketSnapshot,
    PnlPoint,
    PositionView,
    StrategySignalView,
)
from src.execution.alpaca_client import AlpacaGateway
from src.indicators import enrich_bars
from src.options.selector import OptionSelector
from src.risk.manager import RiskManager, TradeState
from src.strategies import (
    BollingerReversionStrategy,
    BreakoutStrategy,
    CompositeStrategy,
    EmaMomentumStrategy,
    RsiExtremeStrategy,
    VwapBounceStrategy,
)
from src.strategies.base import Direction

ET = ZoneInfo("America/New_York")


class TradingEngine:
    def __init__(
        self,
        gateway: AlpacaGateway,
        cfg: EngineConfig,
        force: bool = False,
        dashboard: DashboardState | None = None,
    ):
        self.gateway = gateway
        self.cfg = cfg
        self.force = force
        self.dashboard = dashboard
        self.console = Console()
        equity = gateway.get_account_equity()
        self.risk = RiskManager(cfg=cfg, starting_equity=equity)
        self._starting_equity = equity
        self.selector = OptionSelector(
            trading=gateway.trading,
            option_data=gateway.option_data,
            underlying=cfg.symbol,
            strike_offset=cfg.strike_offset,
            min_bid=cfg.min_option_bid,
            max_ask=cfg.max_option_ask,
            min_open_interest=cfg.min_open_interest,
        )
        strategies = [
            VwapBounceStrategy(),
            EmaMomentumStrategy(),
            BollingerReversionStrategy(),
            BreakoutStrategy(volume_surge_multiplier=cfg.volume_surge_multiplier),
            RsiExtremeStrategy(cfg.rsi_oversold, cfg.rsi_overbought),
        ]
        self.composite = CompositeStrategy(
            strategies=strategies,
            weights=cfg.strategy_weights,
            min_score=cfg.min_composite_score,
        )
        self._sync_positions()
        if self.dashboard:
            self._publish_account()

    def _sync_positions(self) -> None:
        for pos in self.gateway.get_open_option_positions():
            symbol = pos["symbol"]
            qty = int(float(pos["qty"]))
            if qty <= 0 or symbol in self.risk.open_trades:
                continue
            entry = float(pos.get("avg_entry_price") or pos.get("cost_basis", 0)) / max(qty, 1)
            self.risk.open_trades[symbol] = TradeState(
                symbol=symbol,
                qty=qty,
                entry_price=entry,
                entry_time=datetime.now(ET),
                strategy_reason="synced from broker",
            )

    def _log(self, message: str) -> None:
        stamp = datetime.now(ET).strftime("%H:%M:%S")
        self.console.print(f"[dim]{stamp}[/dim] {message}")
        if self.dashboard:
            self.dashboard.publish_log(message)

    def _print_status(self, spot: float, composite_score: float, direction: Direction) -> None:
        table = Table(title="0DTE Engine Status", show_header=True)
        table.add_column("Metric")
        table.add_column("Value")
        table.add_row("SPY", f"${spot:.2f}")
        table.add_row("Signal", f"{direction.value} ({composite_score:.2f})")
        table.add_row("Open", str(len(self.risk.open_trades)))
        table.add_row("Daily trades", str(self.risk.daily_trades))
        table.add_row("Daily PnL", f"${self.risk.daily_pnl:,.2f}")
        self.console.print(table)

    def _publish_account(self) -> None:
        if not self.dashboard:
            return
        account = self.gateway.trading.get_account()
        self.dashboard.update_account(
            equity=float(account.equity),
            buying_power=float(account.buying_power),
            starting_equity=self._starting_equity,
            daily_realized_pnl=self.risk.daily_pnl,
            daily_trades=self.risk.daily_trades,
            open_positions=len(self.risk.open_trades),
            win_count=self.dashboard.account.win_count,
            loss_count=self.dashboard.account.loss_count,
        )

    def _publish_snapshot(self, enriched, result, market_open: bool) -> None:
        if not self.dashboard:
            return
        row = enriched.iloc[-1]
        snapshot = MarketSnapshot(
            timestamp=datetime.now(ET).isoformat(),
            spy_price=float(row["close"]),
            vwap=float(row["vwap"]),
            rsi=float(row["rsi"]),
            ema_fast=float(row["ema_fast"]),
            ema_slow=float(row["ema_slow"]),
            bb_upper=float(row["bb_upper"]),
            bb_lower=float(row["bb_lower"]),
            direction=result.direction.value,
            score=result.score,
            reason=result.reason,
            strategies=[
                StrategySignalView(
                    name=s.name,
                    direction=s.direction.value,
                    strength=s.strength,
                    reason=s.reason,
                )
                for s in result.signals
            ],
            market_open=market_open,
            dry_run=self.cfg.dry_run,
        )
        self.dashboard.publish_snapshot(snapshot)

    def _publish_positions(self) -> float:
        unrealized_total = 0.0
        views: list[PositionView] = []
        now = datetime.now(ET)

        for symbol, trade in self.risk.open_trades.items():
            current = self.selector.current_mid(symbol)
            if current is None:
                current = trade.entry_price
            unrealized = (current - trade.entry_price) * trade.qty * 100
            unrealized_pct = (current - trade.entry_price) / trade.entry_price * 100
            unrealized_total += unrealized
            views.append(
                PositionView(
                    symbol=symbol,
                    qty=trade.qty,
                    entry_price=trade.entry_price,
                    current_price=current,
                    unrealized_pnl=unrealized,
                    unrealized_pnl_pct=unrealized_pct,
                    entry_time=trade.entry_time.isoformat(),
                    strategy_reason=trade.strategy_reason,
                    hold_seconds=int((now - trade.entry_time).total_seconds()),
                )
            )

        if self.dashboard:
            self.dashboard.publish_positions(views)
        return unrealized_total

    def _publish_pnl_point(self, unrealized: float) -> None:
        if not self.dashboard:
            return
        equity = self.gateway.get_account_equity()
        realized = self.risk.daily_pnl
        point = PnlPoint(
            timestamp=datetime.now(ET).isoformat(),
            realized_pnl=realized,
            unrealized_pnl=unrealized,
            total_pnl=realized + unrealized,
            equity=equity,
        )
        self.dashboard.publish_pnl_point(point)

    def _manage_exits(self) -> None:
        for symbol, trade in list(self.risk.open_trades.items()):
            current = self.selector.current_mid(symbol)
            if current is None:
                continue
            reason = self.risk.exit_reason(trade, current)
            if not reason:
                continue
            pnl_pct = (current - trade.entry_price) / trade.entry_price * 100
            self._log(
                f"[yellow]EXIT[/yellow] {symbol} @ ~${current:.2f} ({pnl_pct:+.1f}%) - {reason}"
            )
            if not self.cfg.dry_run:
                client_id = f"sell-{symbol}-{uuid.uuid4().hex[:8]}"
                self.gateway.sell_option(symbol, trade.qty, client_id)
            pnl = self.risk.register_exit(symbol, current)
            self._log(f"Realized PnL ${pnl:,.2f} | Daily ${self.risk.daily_pnl:,.2f}")

            if self.dashboard:
                self.dashboard.publish_trade(
                    DashboardState.make_trade_event(
                        event_type="exit",
                        symbol=symbol,
                        side="sell",
                        qty=trade.qty,
                        price=current,
                        reason=reason,
                        pnl=pnl,
                        pnl_pct=pnl_pct,
                    )
                )
                self._publish_account()

    def _maybe_enter(self, direction: Direction, score: float, reason: str, spot: float) -> None:
        if direction == Direction.FLAT:
            return

        allowed, block_reason = self.risk.can_enter()
        if not allowed:
            if self.cfg.log_signals:
                self._log(f"[dim]Skip entry: {block_reason}[/dim]")
            return

        expiration = self.gateway.today_expiration()
        contract = self.selector.select(direction, spot, expiration)
        if contract is None:
            self._log("[red]No suitable 0DTE contract found[/red]")
            return

        self._log(
            f"[green]ENTRY[/green] {direction.value.upper()} {contract.symbol} "
            f"strike {contract.strike} x{self.cfg.contracts_per_trade} "
            f"@ ~${contract.mid:.2f} | score {score:.2f} | {reason}"
        )

        if self.cfg.dry_run:
            self.risk.register_entry(
                TradeState(
                    symbol=contract.symbol,
                    qty=self.cfg.contracts_per_trade,
                    entry_price=contract.mid,
                    entry_time=datetime.now(ET),
                    strategy_reason=reason,
                )
            )
        else:
            client_id = f"buy-{contract.symbol}-{uuid.uuid4().hex[:8]}"
            self.gateway.buy_option(contract.symbol, self.cfg.contracts_per_trade, client_id)
            self.risk.register_entry(
                TradeState(
                    symbol=contract.symbol,
                    qty=self.cfg.contracts_per_trade,
                    entry_price=contract.mid,
                    entry_time=datetime.now(ET),
                    strategy_reason=reason,
                )
            )

        if self.dashboard:
            self.dashboard.publish_trade(
                DashboardState.make_trade_event(
                    event_type="entry",
                    symbol=contract.symbol,
                    side=direction.value,
                    qty=self.cfg.contracts_per_trade,
                    price=contract.mid,
                    reason=reason,
                )
            )
            self._publish_account()

    def run_once(self) -> None:
        market_open = self.gateway.is_market_open()
        if not self.force and not market_open:
            self._log("[dim]Market closed - waiting[/dim]")
            if self.dashboard:
                self.dashboard.set_engine_status("waiting")
                self._publish_account()
            return

        bars = self.gateway.fetch_intraday_bars(self.cfg.symbol)
        if len(bars) < 30:
            self._log(f"[dim]Warming up bars ({len(bars)}/30)[/dim]")
            if self.dashboard:
                self.dashboard.set_engine_status("warming_up")
            return

        enriched = enrich_bars(bars, self.cfg)
        result = self.composite.evaluate(enriched)
        spot = float(enriched.iloc[-1]["close"])

        if self.cfg.log_signals:
            self._print_status(spot, result.score, result.direction)
            if result.direction != Direction.FLAT:
                self._log(result.reason)

        self._publish_snapshot(enriched, result, market_open or self.force)
        self._manage_exits()

        if not self.force and self.risk.should_force_flat():
            if self.risk.open_trades and not self.cfg.dry_run:
                self.gateway.close_all_option_positions()
            self.risk.open_trades.clear()
            if self.dashboard:
                self.dashboard.set_engine_status("session_flat")
                self._publish_positions()
                self._publish_account()
            return

        self._maybe_enter(result.direction, result.score, result.reason, spot)
        unrealized = self._publish_positions()
        self._publish_pnl_point(unrealized)
        self._publish_account()

        if self.dashboard:
            self.dashboard.set_engine_status("running")

    def run(self) -> None:
        mode = "DRY RUN" if self.cfg.dry_run else "LIVE"
        self._log(f"[bold cyan]Starting 0DTE SPY engine ({mode})[/bold cyan]")
        self._log(
            f"Strategies: VWAP bounce, EMA momentum, Bollinger, breakout, RSI | "
            f"poll {self.cfg.poll_interval_seconds}s"
        )
        if self.dashboard:
            self.dashboard.set_engine_status("running")

        while True:
            try:
                self.run_once()
            except KeyboardInterrupt:
                self._log("[bold]Shutting down[/bold]")
                if self.dashboard:
                    self.dashboard.set_engine_status("stopped")
                break
            except Exception as exc:
                self._log(f"[red]Error: {exc}[/red]")
                if self.dashboard:
                    self.dashboard.set_error(str(exc))
            time.sleep(self.cfg.poll_interval_seconds)
