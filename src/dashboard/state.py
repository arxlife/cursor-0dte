from __future__ import annotations

import asyncio
import json
import threading
import uuid
from collections import deque
from dataclasses import asdict, dataclass, field
from datetime import datetime
from typing import Any
from zoneinfo import ZoneInfo

ET = ZoneInfo("America/New_York")


def _now_iso() -> str:
    return datetime.now(ET).isoformat()


@dataclass
class StrategySignalView:
    name: str
    direction: str
    strength: float
    reason: str


@dataclass
class MarketSnapshot:
    timestamp: str
    spy_price: float
    vwap: float
    rsi: float
    ema_fast: float
    ema_slow: float
    bb_upper: float
    bb_lower: float
    direction: str
    score: float
    reason: str
    strategies: list[StrategySignalView]
    market_open: bool
    dry_run: bool


@dataclass
class PositionView:
    symbol: str
    qty: int
    entry_price: float
    current_price: float
    unrealized_pnl: float
    unrealized_pnl_pct: float
    entry_time: str
    strategy_reason: str
    hold_seconds: int


@dataclass
class TradeEvent:
    id: str
    event_type: str
    symbol: str
    side: str
    qty: int
    price: float
    pnl: float | None
    pnl_pct: float | None
    reason: str
    timestamp: str


@dataclass
class PnlPoint:
    timestamp: str
    realized_pnl: float
    unrealized_pnl: float
    total_pnl: float
    equity: float


@dataclass
class AccountView:
    equity: float
    buying_power: float
    starting_equity: float
    daily_realized_pnl: float
    daily_trades: int
    open_positions: int
    win_count: int
    loss_count: int
    win_rate: float


class DashboardState:
    def __init__(self, max_signals: int = 200, max_trades: int = 500, max_pnl_points: int = 500):
        self._lock = threading.Lock()
        self._subscribers: set[asyncio.Queue] = set()
        self._loop: asyncio.AbstractEventLoop | None = None

        self.max_signals = max_signals
        self.max_trades = max_trades
        self.max_pnl_points = max_pnl_points

        self.latest: MarketSnapshot | None = None
        self.signals: deque[MarketSnapshot] = deque(maxlen=max_signals)
        self.trades: deque[TradeEvent] = deque(maxlen=max_trades)
        self.pnl_curve: deque[PnlPoint] = deque(maxlen=max_pnl_points)
        self.open_positions: list[PositionView] = []
        self.account = AccountView(
            equity=0,
            buying_power=0,
            starting_equity=0,
            daily_realized_pnl=0,
            daily_trades=0,
            open_positions=0,
            win_count=0,
            loss_count=0,
            win_rate=0,
        )
        self.engine_status = "initializing"
        self.last_error: str | None = None
        self.logs: deque[dict[str, str]] = deque(maxlen=300)

    def bind_loop(self, loop: asyncio.AbstractEventLoop) -> None:
        self._loop = loop

    def subscribe(self) -> asyncio.Queue:
        queue: asyncio.Queue = asyncio.Queue(maxsize=100)
        self._subscribers.add(queue)
        return queue

    def unsubscribe(self, queue: asyncio.Queue) -> None:
        self._subscribers.discard(queue)

    def _broadcast(self, event_type: str, payload: dict[str, Any]) -> None:
        message = {"type": event_type, "payload": payload, "ts": _now_iso()}
        if self._loop and self._loop.is_running():
            for queue in list(self._subscribers):
                self._loop.call_soon_threadsafe(self._enqueue, queue, message)
        self._persist_log(event_type, payload)

    def _enqueue(self, queue: asyncio.Queue, message: dict[str, Any]) -> None:
        try:
            queue.put_nowait(message)
        except asyncio.QueueFull:
            pass

    def _persist_log(self, event_type: str, payload: dict[str, Any]) -> None:
        if event_type in {
            "tick",
            "position_update",
            "account",
            "positions",
            "status",
            "pnl",
            "snapshot",
        }:
            return
        summary = payload.get("message") or payload.get("reason") or event_type
        self.logs.append({"ts": _now_iso(), "type": event_type, "message": str(summary)[:240]})

    def set_engine_status(self, status: str) -> None:
        with self._lock:
            self.engine_status = status
        self._broadcast("status", {"engine_status": status})

    def set_error(self, error: str) -> None:
        with self._lock:
            self.last_error = error
        self._broadcast("error", {"message": error})

    def update_account(
        self,
        equity: float,
        buying_power: float,
        starting_equity: float,
        daily_realized_pnl: float,
        daily_trades: int,
        open_positions: int,
        win_count: int,
        loss_count: int,
    ) -> None:
        total = win_count + loss_count
        win_rate = (win_count / total * 100) if total else 0.0
        account = AccountView(
            equity=equity,
            buying_power=buying_power,
            starting_equity=starting_equity,
            daily_realized_pnl=daily_realized_pnl,
            daily_trades=daily_trades,
            open_positions=open_positions,
            win_count=win_count,
            loss_count=loss_count,
            win_rate=win_rate,
        )
        with self._lock:
            self.account = account
        self._broadcast("account", asdict(account))

    def publish_snapshot(self, snapshot: MarketSnapshot) -> None:
        with self._lock:
            self.latest = snapshot
            self.signals.append(snapshot)
        self._broadcast("snapshot", self._snapshot_dict(snapshot))

    def publish_positions(self, positions: list[PositionView]) -> None:
        with self._lock:
            self.open_positions = positions
        self._broadcast("positions", {"items": [asdict(p) for p in positions]})

    def publish_trade(self, trade: TradeEvent) -> None:
        with self._lock:
            self.trades.append(trade)
            if trade.event_type == "exit" and trade.pnl is not None:
                if trade.pnl >= 0:
                    self.account.win_count += 1
                else:
                    self.account.loss_count += 1
        self._broadcast("trade", asdict(trade))

    def publish_pnl_point(self, point: PnlPoint) -> None:
        with self._lock:
            self.pnl_curve.append(point)
        self._broadcast("pnl", asdict(point))

    def publish_log(self, message: str) -> None:
        self._broadcast("log", {"message": message})

    def snapshot_dict(self, snapshot: MarketSnapshot | None = None) -> dict[str, Any]:
        snap = snapshot or self.latest
        if snap is None:
            return {}
        return self._snapshot_dict(snap)

    def _snapshot_dict(self, snapshot: MarketSnapshot) -> dict[str, Any]:
        data = asdict(snapshot)
        data["strategies"] = [asdict(s) for s in snapshot.strategies]
        return data

    def full_state(self) -> dict[str, Any]:
        with self._lock:
            return {
                "engine_status": self.engine_status,
                "last_error": self.last_error,
                "latest": self.snapshot_dict(self.latest) if self.latest else None,
                "signals": [self._snapshot_dict(s) for s in list(self.signals)[-50:]],
                "trades": [asdict(t) for t in self.trades],
                "pnl_curve": [asdict(p) for p in self.pnl_curve],
                "open_positions": [asdict(p) for p in self.open_positions],
                "account": asdict(self.account),
                "logs": list(self.logs)[-80:],
            }

    @staticmethod
    def make_trade_event(
        event_type: str,
        symbol: str,
        side: str,
        qty: int,
        price: float,
        reason: str,
        pnl: float | None = None,
        pnl_pct: float | None = None,
    ) -> TradeEvent:
        return TradeEvent(
            id=uuid.uuid4().hex[:10],
            event_type=event_type,
            symbol=symbol,
            side=side,
            qty=qty,
            price=price,
            pnl=pnl,
            pnl_pct=pnl_pct,
            reason=reason,
            timestamp=_now_iso(),
        )
