from fastapi.testclient import TestClient

from src.dashboard.server import create_app
from src.dashboard.state import DashboardState, MarketSnapshot, StrategySignalView


def test_health_endpoint():
    state = DashboardState()
    client = TestClient(create_app(state))
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json()["ok"] is True


def test_state_endpoint_returns_structure():
    state = DashboardState()
    state.publish_snapshot(
        MarketSnapshot(
            timestamp="2026-06-10T10:00:00-04:00",
            spy_price=500.0,
            vwap=499.5,
            rsi=55.0,
            ema_fast=500.1,
            ema_slow=499.8,
            bb_upper=502.0,
            bb_lower=497.0,
            direction="call",
            score=0.62,
            reason="test",
            strategies=[
                StrategySignalView("vwap_bounce", "call", 0.6, "bounce"),
            ],
            market_open=True,
            dry_run=True,
        )
    )
    client = TestClient(create_app(state))
    response = client.get("/api/state")
    body = response.json()
    assert response.status_code == 200
    assert body["latest"]["spy_price"] == 500.0
    assert body["latest"]["direction"] == "call"
