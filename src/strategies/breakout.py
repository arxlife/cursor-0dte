from __future__ import annotations

import pandas as pd

from .base import Direction, Signal, Strategy


class BreakoutStrategy(Strategy):
    name = "breakout"

    def __init__(self, volume_surge_multiplier: float = 1.8):
        self.volume_surge_multiplier = volume_surge_multiplier

    def evaluate(self, bars: pd.DataFrame) -> Signal:
        if len(bars) < 30:
            return Signal(self.name, Direction.FLAT, 0.0, "insufficient bars")

        window = bars.iloc[-30:-1]
        row = bars.iloc[-1]
        price = float(row["close"])
        high = float(window["high"].max())
        low = float(window["low"].min())
        vol_avg = float(window["volume"].mean())
        vol = float(row["volume"])
        vol_surge = vol >= vol_avg * self.volume_surge_multiplier

        body = abs(row["close"] - row["open"])
        range_ = row["high"] - row["low"]
        strong_candle = range_ > 0 and body / range_ >= 0.6

        if price > high and vol_surge and strong_candle:
            strength = min(1.0, 0.6 + (vol / max(vol_avg, 1) - 1) * 0.1)
            return Signal(self.name, Direction.CALL, strength, "range breakout up + volume")

        if price < low and vol_surge and strong_candle:
            strength = min(1.0, 0.6 + (vol / max(vol_avg, 1) - 1) * 0.1)
            return Signal(self.name, Direction.PUT, strength, "range breakdown + volume")

        atr = float(row["atr"]) if pd.notna(row["atr"]) else 0.0
        if atr > 0:
            move = price - float(bars.iloc[-4]["close"])
            if move > atr * 0.8 and vol_surge:
                return Signal(self.name, Direction.CALL, 0.62, "momentum burst up")
            if move < -atr * 0.8 and vol_surge:
                return Signal(self.name, Direction.PUT, 0.62, "momentum burst down")

        return Signal(self.name, Direction.FLAT, 0.0, "no breakout")
