from src.strategies.base import Direction, Signal, Strategy
from src.strategies.composite import CompositeStrategy


class _FixedStrategy(Strategy):
    def __init__(self, name: str, direction: Direction, strength: float):
        self.name = name
        self._direction = direction
        self._strength = strength

    def evaluate(self, bars):
        return Signal(self.name, self._direction, self._strength, "test")


def test_composite_picks_call_when_above_threshold():
    strategies = [
        _FixedStrategy("a", Direction.CALL, 0.7),
        _FixedStrategy("b", Direction.CALL, 0.6),
    ]
    composite = CompositeStrategy(strategies, {"a": 1.0, "b": 1.0}, min_score=0.5)
    result = composite.evaluate(None)
    assert result.direction == Direction.CALL
    assert result.score >= 0.5


def test_composite_flat_when_below_threshold():
    strategies = [_FixedStrategy("a", Direction.CALL, 0.3)]
    composite = CompositeStrategy(strategies, {"a": 1.0}, min_score=0.5)
    result = composite.evaluate(None)
    assert result.direction == Direction.FLAT


def test_composite_put_wins_over_call():
    strategies = [
        _FixedStrategy("bull", Direction.CALL, 0.55),
        _FixedStrategy("bear", Direction.PUT, 0.9),
    ]
    composite = CompositeStrategy(strategies, {"bull": 1.0, "bear": 1.0}, min_score=0.5)
    result = composite.evaluate(None)
    assert result.direction == Direction.PUT
