from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Literal

from alpaca.data.historical.option import OptionHistoricalDataClient
from alpaca.data.requests import OptionLatestQuoteRequest, OptionSnapshotRequest
from alpaca.trading.client import TradingClient
from alpaca.trading.requests import GetOptionContractsRequest

from src.strategies.base import Direction


@dataclass
class SelectedContract:
    symbol: str
    strike: float
    option_type: Literal["call", "put"]
    bid: float
    ask: float
    mid: float
    open_interest: int


class OptionSelector:
    def __init__(
        self,
        trading: TradingClient,
        option_data: OptionHistoricalDataClient,
        underlying: str,
        strike_offset: int = 0,
        min_bid: float = 0.15,
        max_ask: float = 8.0,
        min_open_interest: int = 50,
    ):
        self.trading = trading
        self.option_data = option_data
        self.underlying = underlying
        self.strike_offset = strike_offset
        self.min_bid = min_bid
        self.max_ask = max_ask
        self.min_open_interest = min_open_interest

    def select(self, direction: Direction, spot: float, expiration: date) -> SelectedContract | None:
        if direction == Direction.FLAT:
            return None

        option_type = "call" if direction == Direction.CALL else "put"
        atm_strike = round(spot)
        if option_type == "call":
            target_strike = atm_strike + self.strike_offset
        else:
            target_strike = atm_strike - self.strike_offset

        request = GetOptionContractsRequest(
            underlying_symbols=[self.underlying],
            expiration_date=expiration,
            type=option_type,
            strike_price_gte=str(target_strike - 2),
            strike_price_lte=str(target_strike + 2),
            status="active",
        )
        contracts = self.trading.get_option_contracts(request)
        if not contracts.option_contracts:
            return None

        best: SelectedContract | None = None
        best_distance = float("inf")

        symbols = [c.symbol for c in contracts.option_contracts[:20]]
        quotes = self._fetch_quotes(symbols)

        for contract in contracts.option_contracts:
            quote = quotes.get(contract.symbol)
            if not quote:
                continue

            bid = float(quote.bid_price or 0)
            ask = float(quote.ask_price or 0)
            if bid < self.min_bid or ask <= 0 or ask > self.max_ask:
                continue

            oi = int(contract.open_interest or 0)
            if oi < self.min_open_interest:
                continue

            distance = abs(float(contract.strike_price) - target_strike)
            spread = ask - bid
            score_distance = distance + spread * 0.5
            if score_distance < best_distance:
                best_distance = score_distance
                best = SelectedContract(
                    symbol=contract.symbol,
                    strike=float(contract.strike_price),
                    option_type=option_type,
                    bid=bid,
                    ask=ask,
                    mid=(bid + ask) / 2,
                    open_interest=oi,
                )

        return best

    def _fetch_quotes(self, symbols: list[str]) -> dict:
        if not symbols:
            return {}
        try:
            snapshots = self.option_data.get_option_snapshot(
                OptionSnapshotRequest(symbol_or_symbols=symbols)
            )
        except Exception:
            snapshots = {}

        quotes: dict = {}
        for symbol, snap in snapshots.items():
            if snap.latest_quote:
                quotes[symbol] = snap.latest_quote

        missing = [s for s in symbols if s not in quotes]
        if missing:
            try:
                latest = self.option_data.get_option_latest_quote(
                    OptionLatestQuoteRequest(symbol_or_symbols=missing)
                )
                quotes.update(latest)
            except Exception:
                pass

        return quotes

    def current_mid(self, symbol: str) -> float | None:
        quotes = self._fetch_quotes([symbol])
        quote = quotes.get(symbol)
        if not quote:
            return None
        bid = float(quote.bid_price or 0)
        ask = float(quote.ask_price or 0)
        if bid <= 0 and ask <= 0:
            return None
        if bid <= 0:
            return ask
        if ask <= 0:
            return bid
        return (bid + ask) / 2
