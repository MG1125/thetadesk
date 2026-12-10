"""RV/IV spread scoring and IV Rank."""
from __future__ import annotations

import asyncio
import math

import pytest

from app.services import ivr, volatility as v
from app.services.cache import set_cached


@pytest.mark.parametrize("spread, mod, edge", [
    (0.10, 15, True), (0.08, 15, True),
    (0.05, 8, True), (0.04, 8, True),
    (0.01, 2, True), (0.00, 2, True),
    (-0.02, -8, False), (-0.04, -8, False),
    (-0.05, -15, False),
])
def test_score_spread_thresholds(spread, mod, edge):
    got_mod, _, got_edge = v._score_spread(spread)
    assert (got_mod, got_edge) == (mod, edge)


class _FakeResponse:
    def __init__(self, payload):
        self._payload = payload

    def raise_for_status(self):
        pass

    def json(self):
        return self._payload


class _FakeClient:
    def __init__(self, payload):
        self._payload = payload

    def __call__(self, *a, **kw):
        return self

    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc):
        return False

    async def get(self, *a, **kw):
        return _FakeResponse(self._payload)


def test_rv_spread_simple_computes_annualised_rv(monkeypatch):
    # Alternating +1% / -1% daily moves.
    closes, px = [], 100.0
    for i in range(31):
        closes.append(px)
        px *= 1.01 if i % 2 == 0 else 1 / 1.01
    monkeypatch.setattr(v.httpx, "AsyncClient", _FakeClient({"results": [{"c": c} for c in closes]}))

    out = asyncio.run(v.get_rv_spread_simple("SPY", current_iv=0.30))
    log_r = [math.log(closes[i + 1] / closes[i]) for i in range(30)]
    mean = sum(log_r) / 30
    expected_rv = math.sqrt(sum((x - mean) ** 2 for x in log_r) / 29 * 252)
    assert out["rv"] == pytest.approx(expected_rv, abs=1e-4)
    assert out["spread"] == pytest.approx(0.30 - out["rv"], abs=1e-4)
    assert out["score_mod"] == v._score_spread(out["spread"])[0]


def test_rv_spread_simple_insufficient_data(monkeypatch):
    monkeypatch.setattr(v.httpx, "AsyncClient", _FakeClient({"results": [{"c": 100}]}))
    out = asyncio.run(v.get_rv_spread_simple("SPY", current_iv=0.2))
    assert out["score_mod"] == 0 and out["edge"] is False


@pytest.mark.parametrize("iv, expected", [(0.10, 0), (0.20, 50), (0.30, 100), (0.05, 0), (0.50, 100)])
def test_iv_rank_scales_and_clamps(iv, expected):
    set_cached("rv_range:SPY", (0.10, 0.30))
    assert asyncio.run(ivr.get_iv_rank("SPY", iv)) == expected


def test_iv_rank_defaults_to_50_on_error(monkeypatch):
    async def boom(_):
        raise RuntimeError("polygon down")

    monkeypatch.setattr(ivr, "_fetch_rv_range", boom)
    assert asyncio.run(ivr.get_iv_rank("SPY", 0.2)) == 50
