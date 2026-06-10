import numpy as np
import pandas as pd

from src.config import EngineConfig
from src.indicators import enrich_bars, ema, rsi, session_vwap


def _sample_bars(n: int = 60) -> pd.DataFrame:
    rng = np.random.default_rng(42)
    close = 500 + np.cumsum(rng.normal(0, 0.3, n))
    return pd.DataFrame(
        {
            "open": close - 0.1,
            "high": close + 0.5,
            "low": close - 0.5,
            "close": close,
            "volume": rng.integers(1000, 5000, n),
        }
    )


def test_ema_length_matches_input():
    series = pd.Series([1.0, 2.0, 3.0, 4.0, 5.0])
    result = ema(series, 3)
    assert len(result) == len(series)


def test_rsi_bounded():
    series = pd.Series(np.sin(np.linspace(0, 12, 60)) + np.linspace(100, 105, 60))
    values = rsi(series, 14).dropna()
    assert not values.empty
    assert values.min() >= 0
    assert values.max() <= 100


def test_session_vwap_reasonable():
    bars = _sample_bars(40)
    vwap = session_vwap(bars)
    assert vwap.iloc[-1] > bars["low"].min()
    assert vwap.iloc[-1] < bars["high"].max()


def test_enrich_bars_adds_columns():
    cfg = EngineConfig()
    enriched = enrich_bars(_sample_bars(60), cfg)
    for col in ("vwap", "ema_fast", "ema_slow", "bb_upper", "rsi", "macd"):
        assert col in enriched.columns
