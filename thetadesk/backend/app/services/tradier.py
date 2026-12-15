"""
Tradier market data (options chains, index quotes).

A Tradier brokerage account includes API market data: real-time quotes and
option chains, with Greeks and IV from ORATS refreshed about hourly. The
developer sandbox gives 15-minute delayed quotes but no Greeks or IV; for
those rows IV is solved from the bid/ask mid so the rest of the app still
works.

Env:
  TRADIER_API_TOKEN  access token (Tradier > Settings > API Access)
  TRADIER_ENV        "production" (default) or "sandbox"
"""

from __future__ import annotations

import asyncio
import math
from datetime import date
from typing import Any

import httpx

from app.config import TRADIER_API_TOKEN, TRADIER_BASE_URL
from app.services.cache import get_cached, set_cached

MAX_PARALLEL = 4   # Tradier allows ~120 market-data requests/minute


class TradierError(Exception):
    def __init__(self, status: int, message: str):
        super().__init__(message)
        self.status  = status
        self.message = message


def enabled() -> bool:
    return bool(TRADIER_API_TOKEN)


def _as_list(val: Any) -> list:
    """Tradier returns a bare object instead of a one-item list, and null for none."""
    if val is None:
        return []
    return val if isinstance(val, list) else [val]


async def _get(client: httpx.AsyncClient, path: str, params: dict[str, Any]) -> dict[str, Any]:
    try:
        r = await client.get(f"{TRADIER_BASE_URL}{path}", params=params)
    except httpx.RequestError as exc:
        raise TradierError(503, f"Could not reach Tradier: {type(exc).__name__}") from None
    if r.status_code == 401:
        raise TradierError(401, "Tradier rejected the token. Check TRADIER_API_TOKEN "
                                "(and TRADIER_ENV=sandbox for a sandbox token).")
    if r.status_code == 429:
        raise TradierError(429, "Tradier rate limit reached. Try again in a minute.")
    if r.status_code >= 400:
        raise TradierError(502, f"Tradier returned HTTP {r.status_code} for {path}")
    try:
        return r.json() or {}
    except ValueError:
        raise TradierError(502, f"Tradier returned a non-JSON response for {path}") from None


def _client() -> httpx.AsyncClient:
    return httpx.AsyncClient(
        timeout=20.0,
        headers={"Authorization": f"Bearer {TRADIER_API_TOKEN}", "Accept": "application/json"},
    )


def _num(val: Any) -> float | None:
    try:
        f = float(val)
    except (TypeError, ValueError):
        return None
    return f if math.isfinite(f) else None


# ── IV from price (sandbox has no Greeks) ────────────────────────────────────

def _bs_price(S: float, K: float, T: float, r: float, sigma: float, call: bool) -> float:
    d1 = (math.log(S / K) + (r + 0.5 * sigma * sigma) * T) / (sigma * math.sqrt(T))
    d2 = d1 - sigma * math.sqrt(T)
    N  = lambda x: 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))  # noqa: E731
    if call:
        return S * N(d1) - K * math.exp(-r * T) * N(d2)
    return K * math.exp(-r * T) * N(-d2) - S * N(-d1)


def implied_vol(price: float, S: float, K: float, T: float, r: float, call: bool) -> float | None:
    """Bisection IV solve. None when the price is outside no-arbitrage bounds."""
    if price <= 0 or S <= 0 or K <= 0 or T <= 0:
        return None
    lo, hi = 0.01, 5.0
    if not (_bs_price(S, K, T, r, lo, call) <= price <= _bs_price(S, K, T, r, hi, call)):
        return None
    for _ in range(80):
        mid = 0.5 * (lo + hi)
        if _bs_price(S, K, T, r, mid, call) < price:
            lo = mid
        else:
            hi = mid
    return round(0.5 * (lo + hi), 4)


# ── Options chain ─────────────────────────────────────────────────────────────

async def get_chain_rows(
    symbol: str, current_price: float, min_dte: int, max_dte: int,
    strike_lo: float, strike_hi: float, risk_free: float = 0.045,
) -> list[dict[str, Any]]:
    """
    Contracts in the DTE and strike window:
    {ticker, contract_type, expiration_date, strike, dte, iv, bid, ask,
     volume, open_interest}. IV is a decimal.
    """
    symbol    = symbol.upper()
    cache_key = f"tradier_chain:{symbol}:{round(current_price)}"
    cached = get_cached(cache_key)
    if cached is not None:
        return cached

    today = date.today()
    async with _client() as client:
        body = await _get(client, "/markets/options/expirations",
                          {"symbol": symbol, "includeAllRoots": "true"})
        exps = [
            d for d in _as_list((body.get("expirations") or {}).get("date"))
            if min_dte <= (date.fromisoformat(d) - today).days <= max_dte
        ]
        if not exps:
            raise TradierError(404, f"Tradier has no {symbol} expirations {min_dte}-{max_dte} DTE away")

        sem = asyncio.Semaphore(MAX_PARALLEL)

        async def one(exp: str) -> list[dict]:
            async with sem:
                b = await _get(client, "/markets/options/chains",
                               {"symbol": symbol, "expiration": exp, "greeks": "true"})
            return _as_list((b.get("options") or {}).get("option"))

        chains = await asyncio.gather(*(one(e) for e in exps))

    rows: list[dict[str, Any]] = []
    for opt in (o for chain in chains for o in chain):
        strike = _num(opt.get("strike"))
        exp    = opt.get("expiration_date")
        ctype  = (opt.get("option_type") or "").lower()
        if strike is None or not exp or ctype not in ("call", "put"):
            continue
        if not (strike_lo <= strike <= strike_hi):
            continue
        dte = (date.fromisoformat(exp) - today).days
        bid, ask = _num(opt.get("bid")), _num(opt.get("ask"))
        bid = bid if bid and bid > 0 else None
        ask = ask if ask and ask > 0 else None

        greeks = opt.get("greeks") or {}
        iv = _num(greeks.get("mid_iv")) or _num(greeks.get("smv_vol"))
        if not iv and bid and ask:
            iv = implied_vol((bid + ask) / 2, current_price, strike, dte / 365.0,
                             risk_free, ctype == "call")
        vol, oi = _num(opt.get("volume")), _num(opt.get("open_interest"))
        rows.append({
            "ticker":          opt.get("symbol", ""),
            "contract_type":   ctype,
            "expiration_date": exp,
            "strike":          strike,
            "dte":             dte,
            "iv":              iv if iv and iv > 0 else None,
            "bid":             bid,
            "ask":             ask,
            "volume":          int(vol) if vol is not None else None,
            "open_interest":   int(oi) if oi is not None else None,
        })

    set_cached(cache_key, rows)
    return rows


async def get_quotes(symbols: list[str]) -> dict[str, float]:
    """Last price per symbol, e.g. ['VIX', 'VIX3M'] (indexes need a brokerage token)."""
    async with _client() as client:
        body = await _get(client, "/markets/quotes", {"symbols": ",".join(symbols)})
    out: dict[str, float] = {}
    for q in _as_list((body.get("quotes") or {}).get("quote")):
        price = _num(q.get("last")) or _num(q.get("close")) or _num(q.get("prevclose"))
        if q.get("symbol") and price:
            out[q["symbol"].upper()] = price
    return out
