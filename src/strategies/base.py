from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from enum import Enum

import pandas as pd


class Direction(str, Enum):
    CALL = "call"
    PUT = "put"
    FLAT = "flat"


@dataclass(frozen=True)
class Signal:
    name: str
    direction: Direction
    strength: float
    reason: str

    def weighted_strength(self, weight: float) -> float:
        if self.direction == Direction.FLAT:
            return 0.0
        return max(0.0, min(1.0, self.strength)) * weight


class Strategy(ABC):
    name: str

    @abstractmethod
    def evaluate(self, bars: pd.DataFrame) -> Signal:
        raise NotImplementedError
