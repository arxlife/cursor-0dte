from __future__ import annotations

import pandas as pd

from .base import Direction, Signal, Strategy


class VwapBounceStrategy(Strategy):
    name = "vwap_bounce"

    def evaluate(self, bars: pd.DataFrame) -> Signal:
        if len(bars) < 5:
            return Signal(self.name, Direction.FLAT, 0.0, "insufficient bars")

        row = bars.iloc[-1]
        prev = bars.iloc[-2]
        price = float(row["close"])
        vwap = float(row["vwap"])
        dist_pct = (price - vwap) / vwap * 100

        touched_vwap = prev["low"] <= prev["vwap"] <= prev["high"]
        reclaim = price > vwap and prev["close"] <= prev["vwap"]
        reject = price < vwap and prev["close"] >= prev["vwap"]

        if touched_vwap and reclaim and dist_pct < 0.15:
            strength = min(1.0, 0.55 + abs(dist_pct) * 2)
            return Signal(self.name, Direction.CALL, strength, "VWAP reclaim bounce")

        if touched_vwap and reject and dist_pct > -0.15:
            strength = min(1.0, 0.55 + abs(dist_pct) * 2)
            return Signal(self.name, Direction.PUT, strength, "VWAP rejection")

        if dist_pct <= -0.25 and row["close"] > row["open"]:
            return Signal(self.name, Direction.CALL, 0.6, "mean reversion below VWAP")
        if dist_pct >= 0.25 and row["close"] < row["open"]:
            return Signal(self.name, Direction.PUT, 0.6, "mean reversion above VWAP")

        return Signal(self.name, Direction.FLAT, 0.0, "no VWAP setup")
