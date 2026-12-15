"""Shared pytest fixtures for the ThetaDesk backend.

Tests never touch the network: anything that would call Polygon, yfinance or
Anthropic is monkeypatched or served from the in-process cache.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.services import cache  # noqa: E402

FIXTURES_DIR = BACKEND_DIR / "app" / "fixtures"
FIXTURE_TICKERS = sorted(p.stem.upper() for p in FIXTURES_DIR.glob("*.json"))


@pytest.fixture(autouse=True)
def _clear_cache():
    """The TTL cache is module-global; isolate every test from the others."""
    cache.clear_cache()
    yield
    cache.clear_cache()


def contract(ctype: str, strike: float, delta: float, bid: float, ask: float,
             expiry: str = "2026-06-19", dte: int = 35, **extra) -> dict:
    """Build one option contract in the shape market_data / fixtures produce."""
    c = {
        "contract_type": ctype, "expiration_date": expiry, "strike": strike,
        "dte": dte, "delta": delta, "bid": bid, "ask": ask,
        "theta": -0.05, "vega": 0.30, "gamma": 0.004, "iv": 0.18,
    }
    c.update(extra)
    return c


@pytest.fixture
def simple_chain() -> list[dict]:
    """A small, hand-priced chain with one expiry 35 DTE out, spot ≈ 100."""
    return [
        contract("put", 95.0, -0.30, 1.90, 2.10),   # mid 2.00
        contract("put", 90.0, -0.20, 0.95, 1.05),   # mid 1.00
        contract("put", 85.0, -0.10, 0.45, 0.55),   # mid 0.50
        contract("call", 105.0, 0.30, 1.70, 1.90),  # mid 1.80
        contract("call", 110.0, 0.20, 0.75, 0.85),  # mid 0.80
        contract("call", 115.0, 0.10, 0.35, 0.45),  # mid 0.40
    ]


def load_fixture(ticker: str) -> dict:
    return json.loads((FIXTURES_DIR / f"{ticker.lower()}.json").read_text())
