"""Options chain falls back Polygon -> Cboe -> yfinance; VIX comes from Cboe first."""
import asyncio
from datetime import date, timedelta

import httpx
import pytest

from app.services import cache, cboe, market_data, vix
from app.services.polygon_client import PolygonError


def _occ(root, exp: date, cp, strike):
    return f"{root}{exp:%y%m%d}{cp}{int(strike * 1000):08d}"


def _cboe_payload(price=500.0):
    exp_in  = date.today() + timedelta(days=35)
    exp_out = date.today() + timedelta(days=5)
    opts = []
    for k in (470, 480, 490, 500, 510, 520):
        for cp in "CP":
            opts.append({"option": _occ("SPY", exp_in, cp, k), "bid": 2.1, "ask": 2.3,
                         "iv": 0.19, "open_interest": 1200, "volume": 300})
    opts.append({"option": _occ("SPY", exp_out, "P", 490), "bid": 1, "ask": 1.1, "iv": 0.2,
                 "open_interest": 10, "volume": 1})              # outside DTE window
    opts.append({"option": _occ("SPY", exp_in, "P", 300), "bid": 0.05, "ask": 0.1, "iv": 0.5,
                 "open_interest": 10, "volume": 1})              # outside strike window
    return {"data": {"symbol": "SPY", "current_price": price, "options": opts}}


@pytest.fixture(autouse=True)
def _reset(monkeypatch):
    cache.clear_cache()
    market_data._yf_cache.clear()
    monkeypatch.setattr(market_data, "_polygon_options_denied_at", None)
    yield
    cache.clear_cache()
    market_data._yf_cache.clear()


@pytest.fixture
def fake_cboe(monkeypatch):
    calls = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(str(request.url))
        path = request.url.path
        if path.endswith("/options/SPY.json"):
            return httpx.Response(200, json=_cboe_payload())
        if path.endswith("/quotes/_VIX.json"):
            return httpx.Response(200, json={"data": {"current_price": 16.5}})
        if path.endswith("/quotes/_VIX3M.json"):
            return httpx.Response(200, json={"data": {"current_price": 18.0}})
        return httpx.Response(404)

    real = httpx.AsyncClient
    monkeypatch.setattr(cboe.httpx, "AsyncClient",
                        lambda **kw: real(transport=httpx.MockTransport(handler), **kw))
    return calls


def test_parse_occ():
    assert cboe.parse_occ("SPY260116C00600000") == ("2026-01-16", "call", 600.0)
    assert cboe.parse_occ("SPY   260116P00512500") == ("2026-01-16", "put", 512.5)
    assert cboe.parse_occ("junk") is None


def test_falls_back_to_cboe_when_polygon_plan_lacks_options(monkeypatch, fake_cboe):
    polygon_calls = []

    async def denied(*_):
        polygon_calls.append(1)
        raise PolygonError(403, "plan")

    def yahoo(*_):
        raise AssertionError("yfinance should not be called")

    monkeypatch.setattr(market_data.polygon_options, "get_options_chain", denied)
    monkeypatch.setattr(market_data, "_fetch_yf_chain", yahoo)

    contracts, source = asyncio.run(market_data.get_options_chain_with_source("SPY", 500.0))
    assert source == "cboe"
    assert len(contracts) == 12                      # window filters applied
    put = next(c for c in contracts if c["contract_type"] == "put" and c["strike"] == 490)
    assert -0.5 < put["delta"] < 0 and put["iv"] == 0.19 and put["bid"] == 2.1
    assert put["underlying_price"] == 500.0 and 25 <= put["dte"] <= 50

    # A 403 is remembered: the next scan skips Polygon instead of spending a request.
    market_data._yf_cache.clear()
    asyncio.run(market_data.get_options_chain_with_source("SPY", 500.0))
    assert len(polygon_calls) == 1


def test_yfinance_is_last_resort(monkeypatch):
    async def fail(*_):
        raise RuntimeError("down")

    monkeypatch.setattr(market_data, "_chain_from_polygon", fail)
    monkeypatch.setattr(market_data, "_chain_from_cboe", fail)
    monkeypatch.setattr(market_data, "_fetch_yf_chain", lambda t, p: [{"strike": 1}])
    _, source = asyncio.run(market_data.get_options_chain_with_source("SPY", 500.0))
    assert source == "yfinance"


def test_all_sources_fail_lists_each(monkeypatch):
    async def fail(*_):
        raise RuntimeError("down")

    def yahoo(*_):
        raise RuntimeError("Too Many Requests")

    monkeypatch.setattr(market_data, "_chain_from_polygon", fail)
    monkeypatch.setattr(market_data, "_chain_from_cboe", fail)
    monkeypatch.setattr(market_data, "_fetch_yf_chain", yahoo)
    with pytest.raises(RuntimeError) as err:
        asyncio.run(market_data.get_options_chain_with_source("SPY", 500.0))
    msg = str(err.value)
    assert "polygon" in msg and "cboe" in msg and "yfinance" in msg


def test_vix_from_cboe(monkeypatch, fake_cboe):
    def yahoo():
        raise AssertionError("yfinance should not be called")

    monkeypatch.setattr(vix, "_fetch_vix_yf", yahoo)
    data = asyncio.run(vix.get_vix_data())
    assert data["vix"] == 16.5 and data["vix3m"] == 18.0
    assert data["term_structure"] == round(16.5 / 18.0, 3) and data["contango"]


def test_etf_earnings_skip_yahoo(monkeypatch):
    def yahoo(*_):
        raise AssertionError("yfinance should not be called")

    monkeypatch.setattr(market_data, "_sync_check_earnings", yahoo)
    assert asyncio.run(market_data.check_earnings_flag("spy", 45)) is False
