from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

from .base import Direction, Signal, Strategy


@dataclass
class CompositeResult:
    direction: Direction
    score: float
    signals: list[Signal]
    reason: str


class CompositeStrategy:
    def __init__(self, strategies: list[Strategy], weights: dict[str, float], min_score: float):
        self.strategies = strategies
        self.weights = weights
        self.min_score = min_score

    def evaluate(self, bars: pd.DataFrame) -> CompositeResult:
        signals = [s.evaluate(bars) for s in self.strategies]
        call_score = 0.0
        put_score = 0.0
        call_votes = 0
        put_votes = 0
        reasons: list[str] = []

        call_weight = 0.0
        put_weight = 0.0

        for signal in signals:
            weight = self.weights.get(signal.name, 1.0)
            ws = signal.weighted_strength(weight)
            if signal.direction == Direction.CALL:
                call_score += ws
                call_weight += weight
                call_votes += 1
                reasons.append(f"+{signal.name}: {signal.reason}")
            elif signal.direction == Direction.PUT:
                put_score += ws
                put_weight += weight
                put_votes += 1
                reasons.append(f"-{signal.name}: {signal.reason}")

        call_norm = call_score / call_weight if call_weight else 0.0
        put_norm = put_score / put_weight if put_weight else 0.0

        if call_norm >= self.min_score and call_norm > put_norm and call_votes >= 1:
            return CompositeResult(
                Direction.CALL,
                call_norm,
                signals,
                " | ".join(reasons[:4]),
            )
        if put_norm >= self.min_score and put_norm > call_norm and put_votes >= 1:
            return CompositeResult(
                Direction.PUT,
                put_norm,
                signals,
                " | ".join(reasons[:4]),
            )

        return CompositeResult(Direction.FLAT, max(call_norm, put_norm), signals, "no consensus")
