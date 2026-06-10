from __future__ import annotations

import pandas as pd

from .base import Direction, Signal, Strategy


class BollingerReversionStrategy(Strategy):
    name = "bollinger_reversion"

    def evaluate(self, bars: pd.DataFrame) -> Signal:
        if len(bars) < 22:
            return Signal(self.name, Direction.FLAT, 0.0, "insufficient bars")

        row = bars.iloc[-1]
        prev = bars.iloc[-2]
        price = float(row["close"])
        lower = float(row["bb_lower"])
        upper = float(row["bb_upper"])
        width = float(row["bb_width"])

        squeeze = width < bars["bb_width"].rolling(50).quantile(0.2).iloc[-1]
        if squeeze:
            return Signal(self.name, Direction.FLAT, 0.0, "BB squeeze — wait")

        pierced_lower = prev["low"] < prev["bb_lower"] and price > lower
        pierced_upper = prev["high"] > prev["bb_upper"] and price < upper

        if pierced_lower and row["close"] > row["open"]:
            return Signal(self.name, Direction.CALL, 0.7, "lower BB bounce")
        if pierced_upper and row["close"] < row["open"]:
            return Signal(self.name, Direction.PUT, 0.7, "upper BB rejection")

        mid = float(row["bb_mid"])
        if price < lower * 1.001:
            return Signal(self.name, Direction.CALL, 0.58, "extended below lower BB")
        if price > upper * 0.999:
            return Signal(self.name, Direction.PUT, 0.58, "extended above upper BB")
        if abs(price - mid) / mid < 0.0005:
            return Signal(self.name, Direction.FLAT, 0.0, "at BB mid")

        return Signal(self.name, Direction.FLAT, 0.0, "no BB setup")
