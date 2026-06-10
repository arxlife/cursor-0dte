from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml
from dotenv import load_dotenv


@dataclass
class EngineConfig:
    symbol: str = "SPY"
    poll_interval_seconds: int = 5
    bar_timeframe: str = "1Min"
    bar_lookback_minutes: int = 390
    session_start: str = "09:35"
    session_end: str = "15:45"
    no_new_entries_after: str = "15:30"
    force_flat_at: str = "15:50"
    expiration: str = "0dte"
    strike_offset: int = 0
    min_option_bid: float = 0.15
    max_option_ask: float = 8.0
    min_open_interest: int = 50
    contracts_per_trade: int = 2
    max_open_positions: int = 4
    max_daily_trades: int = 80
    max_contracts_per_day: int = 120
    take_profit_pct: float = 25.0
    stop_loss_pct: float = 20.0
    trailing_stop_pct: float = 12.0
    max_hold_minutes: int = 12
    daily_loss_limit_pct: float = 3.0
    cooldown_after_loss_seconds: int = 30
    min_composite_score: float = 0.45
    strategy_weights: dict[str, float] = field(
        default_factory=lambda: {
            "vwap_bounce": 1.2,
            "ema_momentum": 1.0,
            "bollinger_reversion": 1.1,
            "breakout": 1.3,
            "rsi_extreme": 0.9,
        }
    )
    ema_fast: int = 9
    ema_slow: int = 21
    bb_period: int = 20
    bb_std: float = 2.0
    rsi_period: int = 14
    rsi_oversold: float = 30.0
    rsi_overbought: float = 70.0
    volume_surge_multiplier: float = 1.8
    dry_run: bool = False
    log_signals: bool = True

    @classmethod
    def from_yaml(cls, path: Path) -> EngineConfig:
        with path.open(encoding="utf-8") as handle:
            raw: dict[str, Any] = yaml.safe_load(handle) or {}
        return cls(**{k: v for k, v in raw.items() if k in cls.__dataclass_fields__})


@dataclass
class AlpacaCredentials:
    api_key: str
    secret_key: str
    paper: bool = True


def load_settings(root: Path | None = None) -> tuple[EngineConfig, AlpacaCredentials]:
    root = root or Path(__file__).resolve().parents[1]
    load_dotenv(root / ".env")

    config_path = Path(os.getenv("ENGINE_CONFIG", root / "config.yaml"))
    if not config_path.is_absolute():
        config_path = root / config_path

    config = EngineConfig.from_yaml(config_path) if config_path.exists() else EngineConfig()

    api_key = os.getenv("ALPACA_API_KEY", "")
    secret_key = os.getenv("ALPACA_SECRET_KEY", "")
    paper = os.getenv("ALPACA_PAPER", "true").lower() in {"1", "true", "yes"}

    if not api_key or not secret_key:
        raise RuntimeError(
            "Missing ALPACA_API_KEY or ALPACA_SECRET_KEY. Copy .env.example to .env."
        )

    return config, AlpacaCredentials(api_key=api_key, secret_key=secret_key, paper=paper)
