from __future__ import annotations

import pandas as pd

from .base import Direction, Signal, Strategy


class RsiExtremeStrategy(Strategy):
    name = "rsi_extreme"

    def __init__(self, oversold: float = 30.0, overbought: float = 70.0):
        self.oversold = oversold
        self.overbought = overbought

    def evaluate(self, bars: pd.DataFrame) -> Signal:
        if len(bars) < 20:
            return Signal(self.name, Direction.FLAT, 0.0, "insufficient bars")

        row = bars.iloc[-1]
        prev = bars.iloc[-2]
        rsi = float(row["rsi"])
        prev_rsi = float(prev["rsi"])

        if prev_rsi < self.oversold <= rsi and row["close"] > row["open"]:
            strength = min(1.0, 0.5 + (self.oversold - prev_rsi) / 20)
            return Signal(self.name, Direction.CALL, strength, "RSI bullish reversal")

        if prev_rsi > self.overbought >= rsi and row["close"] < row["open"]:
            strength = min(1.0, 0.5 + (prev_rsi - self.overbought) / 20)
            return Signal(self.name, Direction.PUT, strength, "RSI bearish reversal")

        if rsi < 25:
            return Signal(self.name, Direction.CALL, 0.52, "deep oversold")
        if rsi > 75:
            return Signal(self.name, Direction.PUT, 0.52, "deep overbought")

        return Signal(self.name, Direction.FLAT, 0.0, "RSI neutral")
