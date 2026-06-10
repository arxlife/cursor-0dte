from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from src.config import EngineConfig

ET = ZoneInfo("America/New_York")


@dataclass
class TradeState:
    symbol: str
    qty: int
    entry_price: float
    entry_time: datetime
    strategy_reason: str
    peak_price: float = 0.0

    def __post_init__(self):
        if self.peak_price <= 0:
            self.peak_price = self.entry_price


@dataclass
class RiskManager:
    cfg: EngineConfig
    starting_equity: float
    open_trades: dict[str, TradeState] = field(default_factory=dict)
    daily_trades: int = 0
    daily_contracts: int = 0
    daily_pnl: float = 0.0
    cooldown_until: datetime | None = None

    def _now(self) -> datetime:
        return datetime.now(ET)

    def _parse_time(self, hhmm: str) -> tuple[int, int]:
        hour, minute = hhmm.split(":")
        return int(hour), int(minute)

    def in_session(self) -> bool:
        now = self._now()
        sh, sm = self._parse_time(self.cfg.session_start)
        eh, em = self._parse_time(self.cfg.session_end)
        start = now.replace(hour=sh, minute=sm, second=0, microsecond=0)
        end = now.replace(hour=eh, minute=em, second=0, microsecond=0)
        return start <= now <= end

    def can_enter(self) -> tuple[bool, str]:
        now = self._now()
        if not self.in_session():
            return False, "outside session"

        nh, nm = self._parse_time(self.cfg.no_new_entries_after)
        cutoff = now.replace(hour=nh, minute=nm, second=0, microsecond=0)
        if now >= cutoff:
            return False, "past entry cutoff"

        if self.cooldown_until and now < self.cooldown_until:
            return False, "cooldown active"

        if len(self.open_trades) >= self.cfg.max_open_positions:
            return False, "max open positions"

        if self.daily_trades >= self.cfg.max_daily_trades:
            return False, "max daily trades"

        if self.daily_contracts + self.cfg.contracts_per_trade > self.cfg.max_contracts_per_day:
            return False, "max daily contracts"

        loss_limit = self.starting_equity * (self.cfg.daily_loss_limit_pct / 100)
        if self.daily_pnl <= -loss_limit:
            return False, "daily loss limit hit"

        return True, "ok"

    def should_force_flat(self) -> bool:
        now = self._now()
        fh, fm = self._parse_time(self.cfg.force_flat_at)
        flat_at = now.replace(hour=fh, minute=fm, second=0, microsecond=0)
        return now >= flat_at

    def register_entry(self, trade: TradeState) -> None:
        self.open_trades[trade.symbol] = trade
        self.daily_trades += 1
        self.daily_contracts += trade.qty

    def register_exit(self, symbol: str, exit_price: float) -> float:
        trade = self.open_trades.pop(symbol)
        pnl = (exit_price - trade.entry_price) * trade.qty * 100
        self.daily_pnl += pnl
        if pnl < 0:
            self.cooldown_until = self._now() + timedelta(
                seconds=self.cfg.cooldown_after_loss_seconds
            )
        return pnl

    def exit_reason(self, trade: TradeState, current_price: float) -> str | None:
        now = self._now()
        trade.peak_price = max(trade.peak_price, current_price)
        pnl_pct = (current_price - trade.entry_price) / trade.entry_price * 100
        peak_drawdown_pct = (trade.peak_price - current_price) / trade.peak_price * 100

        if pnl_pct >= self.cfg.take_profit_pct:
            return f"take profit {pnl_pct:.1f}%"
        if pnl_pct <= -self.cfg.stop_loss_pct:
            return f"stop loss {pnl_pct:.1f}%"
        if peak_drawdown_pct >= self.cfg.trailing_stop_pct and pnl_pct > 0:
            return f"trailing stop from peak {peak_drawdown_pct:.1f}%"
        if now - trade.entry_time >= timedelta(minutes=self.cfg.max_hold_minutes):
            return "max hold time"
        if self.should_force_flat():
            return "session flat"
        return None
