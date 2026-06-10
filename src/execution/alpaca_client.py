from __future__ import annotations

from datetime import date, datetime
from zoneinfo import ZoneInfo

import pandas as pd
from alpaca.data.historical import StockHistoricalDataClient
from alpaca.data.historical.option import OptionHistoricalDataClient
from alpaca.data.requests import StockBarsRequest, StockLatestTradeRequest
from alpaca.data.timeframe import TimeFrame, TimeFrameUnit
from alpaca.trading.client import TradingClient
from alpaca.trading.enums import OrderSide, TimeInForce
from alpaca.trading.requests import MarketOrderRequest

from src.config import AlpacaCredentials, EngineConfig

ET = ZoneInfo("America/New_York")


class AlpacaGateway:
    def __init__(self, creds: AlpacaCredentials, cfg: EngineConfig):
        self.cfg = cfg
        self.trading = TradingClient(creds.api_key, creds.secret_key, paper=creds.paper)
        self.stock_data = StockHistoricalDataClient(creds.api_key, creds.secret_key)
        self.option_data = OptionHistoricalDataClient(creds.api_key, creds.secret_key)

    def get_account_equity(self) -> float:
        account = self.trading.get_account()
        return float(account.equity)

    def is_market_open(self) -> bool:
        clock = self.trading.get_clock()
        return bool(clock.is_open)

    def get_spot_price(self, symbol: str) -> float:
        snapshot = self.stock_data.get_stock_latest_trade(
            StockLatestTradeRequest(symbol_or_symbols=symbol)
        )
        return float(snapshot[symbol].price)

    def fetch_intraday_bars(self, symbol: str) -> pd.DataFrame:
        unit = TimeFrameUnit.Minute
        amount = 1
        if self.cfg.bar_timeframe == "5Min":
            amount = 5
        timeframe = TimeFrame(amount, unit)

        request = StockBarsRequest(
            symbol_or_symbols=symbol,
            timeframe=timeframe,
            limit=min(self.cfg.bar_lookback_minutes // amount, 10000),
        )
        bars = self.stock_data.get_stock_bars(request)
        frame = bars.df
        if frame.empty:
            return pd.DataFrame(columns=["open", "high", "low", "close", "volume"])

        if isinstance(frame.index, pd.MultiIndex):
            frame = frame.reset_index(level=0, drop=True)

        frame = frame.rename(
            columns={
                "open": "open",
                "high": "high",
                "low": "low",
                "close": "close",
                "volume": "volume",
            }
        )
        frame.index = pd.to_datetime(frame.index, utc=True).tz_convert(ET)
        today = datetime.now(ET).date()
        frame = frame[frame.index.date == today]
        return frame[["open", "high", "low", "close", "volume"]].copy()

    def today_expiration(self) -> date:
        return datetime.now(ET).date()

    def buy_option(self, symbol: str, qty: int, client_order_id: str) -> dict:
        order_data = MarketOrderRequest(
            symbol=symbol,
            qty=qty,
            side=OrderSide.BUY,
            time_in_force=TimeInForce.DAY,
            client_order_id=client_order_id,
        )
        order = self.trading.submit_order(order_data)
        return order.model_dump()

    def sell_option(self, symbol: str, qty: int, client_order_id: str) -> dict:
        order_data = MarketOrderRequest(
            symbol=symbol,
            qty=qty,
            side=OrderSide.SELL,
            time_in_force=TimeInForce.DAY,
            client_order_id=client_order_id,
        )
        order = self.trading.submit_order(order_data)
        return order.model_dump()

    def close_all_option_positions(self) -> list[dict]:
        results = []
        for position in self.trading.get_all_positions():
            if position.asset_class != "us_option":
                continue
            qty = abs(int(float(position.qty)))
            if qty <= 0:
                continue
            client_id = f"flat-{position.symbol}-{datetime.now(ET).strftime('%H%M%S%f')}"
            results.append(self.sell_option(position.symbol, qty, client_id))
        return results

    def get_open_option_positions(self) -> list[dict]:
        positions = []
        for position in self.trading.get_all_positions():
            if position.asset_class != "us_option":
                continue
            positions.append(position.model_dump())
        return positions
