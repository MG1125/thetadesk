"""/api/scan in mock mode, served entirely from the offline fixtures."""
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.api.routes import scan as scan_route
from tests.conftest import FIXTURE_TICKERS

client = TestClient(app)


def test_health():
    assert client.get("/health").json() == {"status": "ok"}


@pytest.mark.parametrize("ticker", FIXTURE_TICKERS)
def test_mock_scan_returns_setups_for_every_fixture(ticker):
    r = client.post("/api/scan?mock=1", json={"ticker": ticker.lower()})
    assert r.status_code == 200
    body = r.json()
    assert body["ticker"] == ticker
    assert body["price"] > 0
    assert body["contracts"]
    assert 0 < len(body["discovered_setups"]) <= 10
    for key in ("sparkline", "ticker_ivr", "put_call_skew", "earnings_flag", "rv_iv_score_mod"):
        assert key in body


@pytest.mark.parametrize("ticker", FIXTURE_TICKERS)
def test_fixture_expiries_roll_into_discovery_window(ticker):
    data = scan_route._load_fixture(ticker)
    for c in data["contracts"]:
        assert 25 <= c["dte"] < 25 + 28


def test_mock_scan_unknown_ticker_falls_back_to_spy_chain():
    r = client.post("/api/scan?mock=1", json={"ticker": "ZZZZ"})
    assert r.status_code == 200
    assert r.json()["ticker"] == "ZZZZ"
    assert r.json()["contracts"]


@pytest.mark.xfail(strict=True, reason=(
    "Known gap: /api/scan never fetches the regime, so discover_setups always "
    "runs without regime filtering or boosting."
))
def test_scan_passes_regime_into_discovery(monkeypatch):
    seen = {}
    real = scan_route.discover_setups

    def spy(symbol, price, contracts, regime=None):
        seen["regime"] = regime
        return real(symbol, price, contracts, regime)

    monkeypatch.setattr(scan_route, "discover_setups", spy)
    client.post("/api/scan?mock=1", json={"ticker": "SPY"})
    assert seen["regime"] is not None
