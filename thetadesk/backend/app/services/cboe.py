"""
Cboe delayed quotes (free, no API key).

Yahoo Finance rate-limits requests from cloud hosts such as Render, so the
live scan can't rely on yfinance there. Cboe publishes the same delayed
(~15 min) option chain its own website uses, including bid/ask, IV, volume
and open interest, plus index quotes for VIX and VIX3M.

  Options: https://cdn.cboe.com/api/global/delayed_quotes/options/{SYMBOL}.json
  Quote:   https://cdn.cboe.com/api/global/delayed_quotes/quotes/{SYMBOL}.json
           (indexes take a leading underscore: _VIX, _VIX3M)
"""

from __future__ import annotations

import re
from datetime import date, datetime
from typing import Any

import httpx

from app.services.cache import get_cached, set_cached

CBOE_BASE = "https://cdn.cboe.com/api/global/delayed_quotes"
_HEADERS  = {"User-Agent": "Mozilla/5.0 (ThetaDesk)", "Accept": "application/json"}

# OCC symbol tail: YYMMDD, C or P, strike x 1000 in 8 digits. Root may be padded.
_OCC = re.compile(r"^(?P<root>[A-Z0-9.]+?)\s*(?P<ymd>\d{6})(?P<cp>[CP])(?P<strike>\d{8})$")


class CboeError(Exception):
    pass


async def _get_json(path: str, timeout: float = 20.0) -> dict[str, Any]:
    url = f"{CBOE_BASE}/{path}"
    try:
        async with httpx.AsyncClient(timeout=timeout, headers=_HEADERS,
                                     follow_redirects=True) as client:
            r = await client.get(url)
    except httpx.RequestError as exc:
        raise CboeError(f"Could not reach Cboe: {type(exc).__name__}") from None
    if r.status_code >= 400:
        raise CboeError(f"Cboe returned HTTP {r.status_code} for {path}")
    try:
        return r.json()
    except ValueError:
        raise CboeError("Cboe returned a non-JSON response") from None


def parse_occ(symbol: str) -> tuple[str, str, float] | None:
    """'SPY260116C00600000' -> ('2026-01-16', 'call', 600.0)."""
    m = _OCC.match((symbol or "").strip())
    if not m:
        return None
    exp = datetime.strptime(m["ymd"], "%y%m%d").date().isoformat()
    return exp, "call" if m["cp"] == "C" else "put", int(m["strike"]) / 1000.0


def _num(val: Any) -> float | None:
    try:
        f = float(val)
    except (TypeError, ValueError):
        return None
    return f if f == f and f not in (float("inf"), float("-inf")) else None


async def get_raw_chain(symbol: str) -> dict[str, Any]:
    """Full delayed chain payload's `data` object, cached for the shared TTL."""
    symbol    = symbol.upper()
    cache_key = f"cboe_chain:{symbol}"
    cached = get_cached(cache_key)
    if cached is not None:
        return cached
    body = await _get_json(f"options/{symbol}.json")
    data = body.get("data") or {}
    if not data.get("options"):
        raise CboeError(f"Cboe has no option chain for {symbol}")
    set_cached(cache_key, data)
    return data


async def get_chain_rows(
    symbol: str, min_dte: int, max_dte: int, strike_lo: float, strike_hi: float,
) -> list[dict[str, Any]]:
    """
    Contracts in the DTE and strike window, as plain rows:
    {ticker, contract_type, expiration_date, strike, dte, iv, bid, ask,
     volume, open_interest}. IV is a decimal (0.18 = 18%).
    """
    data  = await get_raw_chain(symbol)
    today = date.today()
    rows: list[dict[str, Any]] = []
    for o in data.get("options") or []:
        parsed = parse_occ(o.get("option", ""))
        if not parsed:
            continue
        exp, contract_type, strike = parsed
        dte = (date.fromisoformat(exp) - today).days
        if not (min_dte <= dte <= max_dte) or not (strike_lo <= strike <= strike_hi):
            continue
        iv = _num(o.get("iv"))
        if iv is not None and iv > 5:      # defensively handle a percent value
            iv = iv / 100.0
        bid, ask = _num(o.get("bid")), _num(o.get("ask"))
        vol, oi  = _num(o.get("volume")), _num(o.get("open_interest"))
        rows.append({
            "ticker":          (o.get("option") or "").strip(),
            "contract_type":   contract_type,
            "expiration_date": exp,
            "strike":          strike,
            "dte":             dte,
            "iv":              iv if iv and iv > 0 else None,
            "bid":             bid if bid and bid > 0 else None,
            "ask":             ask if ask and ask > 0 else None,
            "volume":          int(vol) if vol is not None else None,
            "open_interest":   int(oi) if oi is not None else None,
        })
    return rows


async def get_index_price(symbol: str) -> float:
    """Delayed last price for an index or stock, e.g. '_VIX', '_VIX3M', 'SPY'."""
    body  = await _get_json(f"quotes/{symbol}.json")
    data  = body.get("data") or {}
    price = _num(data.get("current_price")) or _num(data.get("close")) \
        or _num(data.get("prev_day_close"))
    if not price:
        raise CboeError(f"Cboe returned no price for {symbol}")
    return price
