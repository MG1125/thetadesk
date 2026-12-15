"""Black-Scholes Greeks and put/call skew from market_data.py."""
from __future__ import annotations

import pytest

from app.services.market_data import _bs_greeks, compute_put_call_skew
from tests.conftest import contract

# Textbook case: S=100, K=100, T=1y, r=5%, sigma=20%.
S, K, T, R, SIG = 100.0, 100.0, 1.0, 0.05, 0.20


def test_call_greeks_match_reference_values():
    g = _bs_greeks(S, K, T, R, SIG, "call")
    assert g["delta"] == pytest.approx(0.6368, abs=1e-4)
    assert g["gamma"] == pytest.approx(0.018762, abs=1e-6)
    assert g["vega"] == pytest.approx(0.3752, abs=1e-4)        # per 1 vol point
    assert g["theta"] == pytest.approx(-6.414 / 365, abs=1e-4)  # per calendar day


def test_put_greeks_match_reference_values():
    g = _bs_greeks(S, K, T, R, SIG, "put")
    assert g["delta"] == pytest.approx(-0.3632, abs=1e-4)
    assert g["theta"] == pytest.approx(-1.658 / 365, abs=1e-4)


def test_put_call_delta_parity_and_shared_gamma_vega():
    c = _bs_greeks(510, 500, 40 / 365, R, 0.18, "call")
    p = _bs_greeks(510, 500, 40 / 365, R, 0.18, "put")
    assert c["delta"] - p["delta"] == pytest.approx(1.0, abs=2e-4)
    assert c["gamma"] == p["gamma"]
    assert c["vega"] == p["vega"]


@pytest.mark.parametrize("args", [
    (100, 100, 0, R, SIG),     # expired
    (100, 100, 1, R, 0),       # zero vol
    (0, 100, 1, R, SIG),       # bad spot
    (100, 0, 1, R, SIG),       # bad strike
])
def test_degenerate_inputs_return_zero_greeks(args):
    assert _bs_greeks(*args, "put") == {"delta": 0.0, "gamma": 0.0, "theta": 0.0, "vega": 0.0}


def test_skew_ratio_uses_contracts_nearest_25_delta():
    chain = [
        contract("put", 95, -0.25, 1, 1, iv=0.22),
        contract("put", 97, -0.29, 1, 1, iv=0.30),
        contract("call", 105, 0.24, 1, 1, iv=0.20),
        contract("call", 103, 0.40, 1, 1, iv=0.50),  # outside the wing band
    ]
    assert compute_put_call_skew(chain) == pytest.approx(1.1)


def test_skew_none_without_both_wings():
    assert compute_put_call_skew([contract("put", 95, -0.25, 1, 1)]) is None
