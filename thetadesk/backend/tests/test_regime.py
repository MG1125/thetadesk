"""Market regime classifier."""
from __future__ import annotations

import asyncio

import pytest

from app.services import regime as r


@pytest.mark.parametrize("vix, ts, ma, expected", [
    (30.0, 1.10,  0.00, "HIGH_VOL_FEAR"),
    (28.0, 0.90,  0.10, "HIGH_VOL_FEAR"),      # VIX wins over trend
    (14.0, 0.85,  0.00, "LOW_VOL_GRIND"),
    (14.0, 0.95,  0.00, "MEAN_REVERTING"),     # low VIX but no contango
    (18.0, 0.90,  0.05, "TRENDING_BULL"),
    (18.0, 0.90, -0.05, "TRENDING_BEAR"),
    (18.0, 0.90,  0.02, "MEAN_REVERTING"),
    (18.0, 0.90,  0.025, "MEAN_REVERTING"),    # boundary is inclusive
    (23.0, 0.90,  0.00, "TRANSITIONAL"),       # range-bound but VIX too high
    (18.0, 0.90,  0.03, "TRANSITIONAL"),       # between MR band and trend
    (18.0, 0.90,  0.04, "TRANSITIONAL"),       # trend needs strictly > 4%
])
def test_classify(vix, ts, ma, expected):
    assert r._classify(vix, ts, ma, 0.0) == expected


def test_regime_map_entries_are_complete_and_consistent():
    for key, info in r.REGIME_MAP.items():
        assert {"label", "optimal", "avoid", "description", "color"} <= info.keys(), key
        assert not set(info["optimal"]) & set(info["avoid"]), key


def _run(coro):
    return asyncio.run(coro)


def test_classify_regime_uses_inputs(monkeypatch):
    async def vix():
        return {"vix": 16.0, "vix3m": 18.0, "term_structure": 0.89, "contango": True}

    async def ma(_):
        return 0.06

    monkeypatch.setattr(r, "get_vix_data", vix)
    monkeypatch.setattr(r, "_get_price_vs_ma50", ma)
    out = _run(r.classify_regime("SPY", rv_iv_spread=0.03))
    assert out["regime"] == "TRENDING_BULL"
    assert out["optimal_strategies"] == r.REGIME_MAP["TRENDING_BULL"]["optimal"]
    assert out["inputs"]["price_vs_ma50"] == 6.0
    assert out["inputs"]["rv_iv_spread"] == 0.03


def test_classify_regime_falls_back_when_data_sources_fail(monkeypatch):
    async def boom(*_):
        raise RuntimeError("network down")

    monkeypatch.setattr(r, "get_vix_data", boom)
    monkeypatch.setattr(r, "_get_price_vs_ma50", boom)
    out = _run(r.classify_regime("SPY"))
    # Defaults: VIX 18, flat vs MA50 -> range-bound
    assert out["regime"] == "MEAN_REVERTING"
    assert out["inputs"]["vix"] == 18.0
