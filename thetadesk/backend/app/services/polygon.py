"""
Polygon.io options chain service.

Fetches live price snapshots and filtered options chains.
Filters: 25–50 DTE, strikes within ±10% of current price.
"""

from __future__ import annotations

from datetime import date, timedelta
from typing import Any

import httpx

from app.config import POLYGON_API_KEY

BASE = "https://api.polygon.io"
TIMEOUT = httpx.Timeout(15.0)


async def get_stock_snapshot(ticker: str) -> dict[str, Any]:
    """Return current price and today's % change for a ticker."""
    url = f"{BASE}/v2/snapshot/locale/us/markets/stocks/tickers/{ticker}"
    async with httpx.AsyncClient(timeout=TIMEOUT) as client:
        r = await client.get(url, params={"apiKey": POLYGON_API_KEY})
        r.raise_for_status()

    t = r.json()["ticker"]
    # Prefer last trade price; fall back to day close then prev-day close
    price: float = (
        (t.get("lastTrade") or {}).get("p")
        or (t.get("day") or {}).get("c")
        or (t.get("prevDay") or {}).get("c")
        or 0.0
    )
    change_pct: float = t.get("todaysChangePerc") or 0.0
    return {"price": round(float(price), 2), "change_pct": round(float(change_pct), 4)}


async def get_options_chain(ticker: str, current_price: float) -> list[dict[str, Any]]:
    """
    Fetch and filter options contracts for ticker.

    Criteria:
    - Expiration: 25–50 calendar days from today
    - Strike: within ±10% of current_price
    - Handles Polygon pagination automatically
    """
    today = date.today()
    min_exp = (today + timedelta(days=25)).isoformat()
    max_exp = (today + timedelta(days=50)).isoformat()
    strike_lo = round(current_price * 0.90, 2)
    strike_hi = round(current_price * 1.10, 2)

    url = f"{BASE}/v3/snapshot/options/{ticker}"
    params: dict[str, Any] = {
        "expiration_date.gte": min_exp,
        "expiration_date.lte": max_exp,
        "strike_price.gte": strike_lo,
        "strike_price.lte": strike_hi,
        "limit": 250,
        "apiKey": POLYGON_API_KEY,
    }

    raw: list[dict] = []
    async with httpx.AsyncClient(timeout=TIMEOUT) as client:
        while True:
            r = await client.get(url, params=params)
            r.raise_for_status()
            body = r.json()
            raw.extend(body.get("results") or [])
            next_url: str | None = body.get("next_url")
            if not next_url:
                break
            # next_url already contains all query params except apiKey
            url = next_url
            params = {"apiKey": POLYGON_API_KEY}

    contracts: list[dict[str, Any]] = []
    for item in raw:
        details: dict = item.get("details") or {}
        greeks: dict = item.get("greeks") or {}
        quote: dict = item.get("last_quote") or {}
        day: dict = item.get("day") or {}

        exp_str: str | None = details.get("expiration_date")
        if not exp_str:
            continue

        dte = (date.fromisoformat(exp_str) - today).days
        if not (25 <= dte <= 50):
            continue

        contracts.append({
            "ticker":          details.get("ticker", ""),
            "contract_type":   details.get("contract_type", ""),
            "expiration_date": exp_str,
            "strike":          details.get("strike_price"),
            "dte":             dte,
            # Greeks — may be None on lower Polygon tiers
            "delta":           greeks.get("delta"),
            "theta":           greeks.get("theta"),
            "vega":            greeks.get("vega"),
            "gamma":           greeks.get("gamma"),
            "iv":              item.get("implied_volatility"),
            # Quote
            "bid":             quote.get("bid"),
            "ask":             quote.get("ask"),
            # Activity
            "volume":          day.get("volume"),
            "open_interest":   item.get("open_interest"),
            "underlying_price": current_price,
        })

    # Sort by expiration then strike for predictable ordering
    return sorted(contracts, key=lambda c: (c["expiration_date"], c["strike"] or 0))
