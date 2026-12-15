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


def test_scan_passes_regime_into_discovery(monkeypatch):
    seen = {}
    real = scan_route.discover_setups

    def spy(symbol, price, contracts, regime=None):
        seen["regime"] = regime
        return real(symbol, price, contracts, regime)

    monkeypatch.setattr(scan_route, "discover_setups", spy)
    client.post("/api/scan?mock=1", json={"ticker": "SPY"})
    assert seen["regime"] is not None


def test_mock_scan_respects_fixture_regime(monkeypatch):
    real = scan_route._load_fixture

    def with_regime(ticker):
        data = real(ticker)
        data["regime"] = {"regime": "TRENDING_BEAR",
                          "avoid_strategies": ["Short Put", "Put Credit Spread"],
                          "optimal_strategies": ["Call Credit Spread"]}
        return data

    monkeypatch.setattr(scan_route, "_load_fixture", with_regime)
    body = client.post("/api/scan?mock=1", json={"ticker": "SPY"}).json()
    strategies = {s["strategy"] for s in body["discovered_setups"]}
    assert strategies and not strategies & {"Short Put", "Put Credit Spread"}
    assert body["regime"]["regime"] == "TRENDING_BEAR"


def test_live_scan_fetches_regime_and_filters(monkeypatch):
    """Live path with every network call stubbed out."""
    fixture = scan_route._load_fixture("QQQ")

    async def snapshot(_):
        return {"price": fixture["price"], "change_pct": 0.1}

    async def sparkline(_):
        return [1.0, 2.0]

    async def chain(_, __):
        return fixture["contracts"], "cboe"

    async def regime(_):
        return {"regime": "TRENDING_BULL", "avoid_strategies": ["Call Credit Spread"],
                "optimal_strategies": ["Short Put"]}

    async def ivr(*_):
        return 40

    async def rv(*_):
        return {"score_mod": 2}

    async def earnings(*_):
        return False

    for name, fn in {
        "get_stock_snapshot": snapshot, "get_sparkline": sparkline,
        "get_options_chain_with_source": chain, "classify_regime": regime,
        "get_iv_rank": ivr, "get_rv_spread_simple": rv, "check_earnings_flag": earnings,
    }.items():
        monkeypatch.setattr(scan_route, name, fn)

    r = client.post("/api/scan", json={"ticker": "QQQ"})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["regime"]["regime"] == "TRENDING_BULL"
    assert body["chain_source"] == "cboe"
    strategies = [s["strategy"] for s in body["discovered_setups"]]
    assert strategies and "Call Credit Spread" not in strategies
