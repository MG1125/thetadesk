"""Tradier options chain + VIX adapter."""
import asyncio
import math
from datetime import date, timedelta

import httpx
import pytest

from app.services import cache, market_data, tradier, vix


EXP_IN  = (date.today() + timedelta(days=35)).isoformat()
EXP_IN2 = (date.today() + timedelta(days=42)).isoformat()
EXP_OUT = (date.today() + timedelta(days=7)).isoformat()


def _opt(exp, ctype, strike, greeks=True):
    o = {"symbol": f"SPY{ctype[0].upper()}{strike}", "option_type": ctype, "strike": strike,
         "expiration_date": exp, "bid": 4.0, "ask": 4.2, "volume": 100, "open_interest": 900}
    o["greeks"] = {"mid_iv": 0.21, "smv_vol": 0.2} if greeks else None
    return o


@pytest.fixture
def fake_tradier(monkeypatch):
    calls = []
    state = {"greeks": True, "status": 200}

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        if state["status"] != 200:
            return httpx.Response(state["status"])
        path, q = request.url.path, request.url.params
        if path.endswith("/markets/options/expirations"):
            return httpx.Response(200, json={"expirations": {"date": [EXP_OUT, EXP_IN, EXP_IN2]}})
        if path.endswith("/markets/options/chains"):
            exp = q["expiration"]
            if exp == EXP_IN2:   # single contract: Tradier returns a bare object
                return httpx.Response(200, json={"options": {"option": _opt(exp, "put", 490, state["greeks"])}})
            return httpx.Response(200, json={"options": {"option": [
                _opt(exp, "put", 490, state["greeks"]), _opt(exp, "call", 510, state["greeks"]),
                _opt(exp, "put", 300, state["greeks"]),          # outside strike window
            ]}})
        if path.endswith("/markets/quotes"):
            return httpx.Response(200, json={"quotes": {"quote": [
                {"symbol": "VIX", "last": 15.0}, {"symbol": "VIX3M", "last": 17.5}]}})
        return httpx.Response(404)

    real = httpx.AsyncClient
    monkeypatch.setattr(tradier.httpx, "AsyncClient",
                        lambda **kw: real(transport=httpx.MockTransport(handler), **kw))
    monkeypatch.setattr(tradier, "TRADIER_API_TOKEN", "tok")
    cache.clear_cache()
    market_data._yf_cache.clear()
    monkeypatch.setattr(market_data, "_polygon_options_denied_at", None)
    yield calls, state
    cache.clear_cache()
    market_data._yf_cache.clear()


def _polygon_denied(monkeypatch):
    async def denied(*_):
        raise market_data.PolygonError(403, "plan")
    monkeypatch.setattr(market_data.polygon_options, "get_options_chain", denied)


def test_chain_from_tradier_is_used_before_cboe(monkeypatch, fake_tradier):
    calls, _ = fake_tradier
    _polygon_denied(monkeypatch)

    async def cboe_fail(*_):
        raise AssertionError("cboe should not be called")
    monkeypatch.setattr(market_data, "_chain_from_cboe", cboe_fail)

    contracts, source = asyncio.run(market_data.get_options_chain_with_source("SPY", 500.0))
    assert source == "tradier"
    assert len(contracts) == 3                       # 2 + 1 bare object, filters applied
    assert {c["expiration_date"] for c in contracts} == {EXP_IN, EXP_IN2}
    put = contracts[0]
    assert put["iv"] == 0.21 and put["bid"] == 4.0 and -0.5 < put["delta"] < 0
    assert calls[0].headers["Authorization"] == "Bearer tok"
    # 1 expirations call + 2 chain calls (the 7-DTE expiry is never fetched)
    assert len(calls) == 3


def test_sandbox_rows_get_iv_from_mid_price(monkeypatch, fake_tradier):
    _, state = fake_tradier
    state["greeks"] = False
    rows = asyncio.run(tradier.get_chain_rows("SPY", 500.0, 25, 50, 450, 550))
    assert rows and all(r["iv"] and 0.05 < r["iv"] < 1.0 for r in rows)


def test_implied_vol_round_trips():
    price = tradier._bs_price(100, 95, 40 / 365, 0.045, 0.25, call=False)
    assert math.isclose(tradier.implied_vol(price, 100, 95, 40 / 365, 0.045, False), 0.25, abs_tol=1e-3)
    assert tradier.implied_vol(0.0, 100, 95, 0.1, 0.045, False) is None


def test_bad_token_is_explained(fake_tradier):
    _, state = fake_tradier
    state["status"] = 401
    with pytest.raises(tradier.TradierError) as err:
        asyncio.run(tradier.get_chain_rows("SPY", 500.0, 25, 50, 450, 550))
    assert "TRADIER_API_TOKEN" in err.value.message


def test_skipped_without_token(monkeypatch):
    monkeypatch.setattr(tradier, "TRADIER_API_TOKEN", "")
    with pytest.raises(RuntimeError, match="not set"):
        asyncio.run(market_data._chain_from_tradier("SPY", 500.0))


def test_vix_from_tradier(monkeypatch, fake_tradier):
    async def cboe_fail():
        raise AssertionError("cboe should not be called")
    monkeypatch.setattr(vix, "_fetch_vix_cboe", cboe_fail)
    data = asyncio.run(vix.get_vix_data())
    assert data["vix"] == 15.0 and data["vix3m"] == 17.5
