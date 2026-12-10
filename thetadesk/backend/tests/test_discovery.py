"""Strategy discovery engine: leg selection, credit/risk math, ranking."""
from __future__ import annotations

import pytest

from app.services import discovery as d
from tests.conftest import FIXTURE_TICKERS, contract, load_fixture


# ── Leg helpers ───────────────────────────────────────────────────────────────

def test_mid_uses_bid_and_ask():
    assert d._mid({"bid": 1.0, "ask": 1.5}) == pytest.approx(1.25)


def test_mid_falls_back_to_bid_when_ask_missing():
    assert d._mid({"bid": 2.0, "ask": None}) == pytest.approx(2.0)


def test_nearest_delta_put_matches_negative_target(simple_chain):
    c = d._nearest_delta(simple_chain, "put", "2026-06-19", 0.20)
    assert c["strike"] == 90.0


def test_nearest_delta_call_matches_positive_target(simple_chain):
    c = d._nearest_delta(simple_chain, "call", "2026-06-19", 0.30)
    assert c["strike"] == 105.0


def test_nearest_delta_skips_illiquid_contracts():
    chain = [
        contract("put", 90.0, -0.20, 0.05, 0.10),  # bid not > 0.05
        contract("put", 88.0, -0.15, 0.50, 0.60),
    ]
    assert d._nearest_delta(chain, "put", "2026-06-19", 0.20)["strike"] == 88.0


def test_nearest_delta_returns_none_for_other_expiry(simple_chain):
    assert d._nearest_delta(simple_chain, "put", "2030-01-01", 0.20) is None


def test_long_leg_picks_adjacent_strike(simple_chain):
    assert d._long_leg(simple_chain, "put", "2026-06-19", 95.0, "lower")["strike"] == 90.0
    assert d._long_leg(simple_chain, "call", "2026-06-19", 105.0, "higher")["strike"] == 110.0


def test_long_leg_none_when_no_further_strike(simple_chain):
    assert d._long_leg(simple_chain, "put", "2026-06-19", 85.0, "lower") is None


# ── Setup constructors ────────────────────────────────────────────────────────

def test_short_put_math(simple_chain):
    s = d._short_put(simple_chain, "2026-06-19", 0.30, "TEST", 100.0)
    assert s["strategy"] == "Short Put" and s["bias"] == "bull"
    assert s["credit"] == pytest.approx(2.00)
    assert s["max_gain"] == 200
    assert s["max_loss"] == round((95.0 - 2.00) * 100)
    assert s["prob"] == 70
    assert s["long_strike"] is None


def test_put_credit_spread_math(simple_chain):
    s = d._put_credit_spread(simple_chain, "2026-06-19", 0.30, "TEST", 100.0)
    assert (s["short_strike"], s["long_strike"]) == (95.0, 90.0)
    assert s["credit"] == pytest.approx(1.00)          # 2.00 - 1.00
    assert s["max_gain"] == 100
    assert s["max_loss"] == 400                        # (5 wide - 1.00) * 100
    assert s["strikes"] == "$95.0 / $90.0"


def test_call_credit_spread_math(simple_chain):
    s = d._call_credit_spread(simple_chain, "2026-06-19", 0.30, "TEST", 100.0)
    assert s["bias"] == "bear"
    assert (s["short_strike"], s["long_strike"]) == (105.0, 110.0)
    assert s["credit"] == pytest.approx(1.00)
    assert s["max_loss"] == 400


def test_iron_condor_math(simple_chain):
    s = d._iron_condor(simple_chain, "2026-06-19", 0.30, 0.30, "TEST", 100.0)
    assert s["bias"] == "neutral"
    assert s["credit"] == pytest.approx(2.00)          # 1.00 put side + 1.00 call side
    assert s["max_gain"] == 200
    assert s["max_loss"] == 300                        # (5 wide - 2.00) * 100
    assert (s["long_strike"], s["short_strike"]) == (90.0, 95.0)
    assert (s["short_call_strike"], s["long_call_strike"]) == (105.0, 110.0)


def test_spread_rejected_when_credit_too_small():
    chain = [
        contract("put", 95.0, -0.30, 1.00, 1.02),
        contract("put", 90.0, -0.20, 0.99, 1.01),
    ]
    assert d._put_credit_spread(chain, "2026-06-19", 0.30, "T", 100.0) is None


# ── EV and Kelly ──────────────────────────────────────────────────────────────

def test_ev_negative_for_far_otm_low_credit():
    # 95% PoP but tiny credit vs. a large loss should not look like free money.
    assert d._ev(0.10, 4.90, 0.95) < 0


def test_kelly_zero_when_ev_not_positive():
    assert d._kelly(-0.1, 1.0, 4.0) == 0.0
    assert d._kelly(0.0, 1.0, 4.0) == 0.0


def test_kelly_is_capped_at_quarter():
    assert d._kelly(10.0, 9.0, 10.0) <= 0.25


@pytest.mark.xfail(strict=True, reason=(
    "Known bug: discover_setups passes max_loss already net of credit, and _ev "
    "subtracts credit again, so EV overstates by (1-p)*credit."
))
def test_ev_of_spread_matches_textbook_formula(simple_chain):
    s = d._put_credit_spread(simple_chain, "2026-06-19", 0.30, "T", 100.0)
    p = s["prob"] / 100
    expected = p * s["credit"] - (1 - p) * (s["max_loss"] / 100)
    assert s["ev"] == pytest.approx(expected, abs=1e-4)


@pytest.mark.xfail(strict=True, reason=(
    "Known bug: _kelly derives win probability from the payoff ratio instead of "
    "PoP, so it is 0 for any spread whose credit is below its net risk."
))
def test_kelly_positive_for_positive_ev_spread():
    # 1.00 credit on a 5-wide spread at 85% PoP: EV = .85*1 - .15*4 = +0.25.
    ev = 0.85 * 1.00 - 0.15 * 4.00
    assert ev > 0
    assert d._kelly(ev, 1.00, 5.00) > 0


@pytest.mark.xfail(strict=True, reason=(
    "Known bug: iron condor PoP averages the two sides; it should be about "
    "1 - (|put delta| + |call delta|)."
))
def test_iron_condor_prob_accounts_for_both_sides(simple_chain):
    s = d._iron_condor(simple_chain, "2026-06-19", 0.30, 0.30, "T", 100.0)
    assert s["prob"] == 40


# ── discover_setups ───────────────────────────────────────────────────────────

def test_discover_skips_expiries_outside_dte_window():
    chain = [
        contract("put", 95.0, -0.30, 1.90, 2.10, expiry="2026-01-01", dte=10),
        contract("put", 90.0, -0.20, 0.95, 1.05, expiry="2026-01-01", dte=10),
        contract("put", 95.0, -0.30, 1.90, 2.10, expiry="2027-01-01", dte=60),
        contract("put", 90.0, -0.20, 0.95, 1.05, expiry="2027-01-01", dte=60),
    ]
    assert d.discover_setups("T", 100.0, chain) == []


def test_discover_dedupes_and_caps_at_ten(simple_chain):
    out = d.discover_setups("T", 100.0, simple_chain)
    keys = [f"{s['strategy']}:{s['strikes']}:{s['expiry']}" for s in out]
    assert len(keys) == len(set(keys))
    assert 0 < len(out) <= 10


def test_discover_sorted_by_ev_without_regime(simple_chain):
    out = d.discover_setups("T", 100.0, simple_chain)
    evs = [s["ev"] for s in out]
    assert evs == sorted(evs, reverse=True)


def test_discover_drops_avoided_strategies(simple_chain):
    regime = {"avoid_strategies": ["Short Put", "Iron Condor"], "optimal_strategies": []}
    out = d.discover_setups("T", 100.0, simple_chain, regime)
    assert out
    assert not {s["strategy"] for s in out} & {"Short Put", "Iron Condor"}


def test_discover_boosts_optimal_strategies(simple_chain):
    regime = {"avoid_strategies": [], "optimal_strategies": ["Call Credit Spread"]}
    out = d.discover_setups("T", 100.0, simple_chain, regime)
    scored = [s["ev"] * (1.5 if s["strategy"] == "Call Credit Spread" else 1.0) for s in out]
    assert scored == sorted(scored, reverse=True)


@pytest.mark.xfail(strict=True, reason=(
    "Known bug: the discovery cache key ignores the regime, so a second call "
    "within 10 minutes returns the first call's unfiltered result."
))
def test_discover_cache_respects_regime(simple_chain):
    d.discover_setups("T", 100.0, simple_chain)
    regime = {"avoid_strategies": ["Short Put"], "optimal_strategies": []}
    out = d.discover_setups("T", 100.0, simple_chain, regime)
    assert "Short Put" not in {s["strategy"] for s in out}


# ── Invariants over the real per-ticker fixtures ─────────────────────────────

@pytest.mark.parametrize("ticker", FIXTURE_TICKERS)
def test_fixture_setups_are_well_formed(ticker):
    data = load_fixture(ticker)
    out = d.discover_setups(ticker, data["price"], data["contracts"])
    assert out, f"no setups discovered for {ticker}"
    for s in out:
        assert s["credit"] > 0
        assert s["max_gain"] == round(s["credit"] * 100)
        assert s["max_loss"] > 0
        assert 0 < s["prob"] < 100
        assert 20 <= s["dte"] <= 52
        assert 0.0 <= s["kelly"] <= 0.25
        if s["strategy"] == "Put Credit Spread":
            assert s["long_strike"] < s["short_strike"] < data["price"]
        if s["strategy"] == "Call Credit Spread":
            assert data["price"] < s["short_strike"] < s["long_strike"]
        if s["strategy"] == "Iron Condor":
            assert s["long_strike"] < s["short_strike"] < s["short_call_strike"] < s["long_call_strike"]
        if s["long_strike"] is not None:
            width = abs(s["short_strike"] - s["long_strike"])
            assert s["credit"] < width, "credit can never exceed spread width"
