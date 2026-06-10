from __future__ import annotations

import pandas as pd

from .base import Direction, Signal, Strategy


class EmaMomentumStrategy(Strategy):
    name = "ema_momentum"

    def evaluate(self, bars: pd.DataFrame) -> Signal:
        if len(bars) < 25:
            return Signal(self.name, Direction.FLAT, 0.0, "insufficient bars")

        row = bars.iloc[-1]
        prev = bars.iloc[-2]
        fast = float(row["ema_fast"])
        slow = float(row["ema_slow"])
        price = float(row["close"])
        hist = float(row["macd_hist"])
        prev_hist = float(prev["macd_hist"])

        bullish_cross = prev["ema_fast"] <= prev["ema_slow"] and fast > slow
        bearish_cross = prev["ema_fast"] >= prev["ema_slow"] and fast < slow
        momentum_up = hist > 0 and hist > prev_hist and price > fast > slow
        momentum_down = hist < 0 and hist < prev_hist and price < fast < slow

        if bullish_cross or momentum_up:
            strength = 0.65 if bullish_cross else 0.55
            return Signal(self.name, Direction.CALL, strength, "EMA/MACD bullish momentum")

        if bearish_cross or momentum_down:
            strength = 0.65 if bearish_cross else 0.55
            return Signal(self.name, Direction.PUT, strength, "EMA/MACD bearish momentum")

        return Signal(self.name, Direction.FLAT, 0.0, "no EMA momentum")
