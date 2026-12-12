"""
Shared Polygon.io (now Massive) client for daily bars.

Why this exists: the free Polygon/Massive plan allows 5 requests per minute.
A single scan used to make 4-6 separate /v2/aggs calls for the same ticker
(prev close, sparkline, IV rank, RV, MA50), so the second or third scan in a
minute failed with HTTP 429. Every service now reads from one cached
~200-day daily-bar fetch per ticker, so a ticker costs one request per
cache window.

The API key is sent in the Authorization header, never in the URL, so it
cannot leak into error messages that are returned to the browser.
"""

from __future__ import annotations

import asyncio
from datetime import datetime, timedelta
from typing import Any

import httpx

from app.config import POLYGON_API_KEY, POLYGON_BASE_URL
from app.services.cache import get_cached, set_cached

BARS_LOOKBACK_DAYS = 200      # calendar days; covers IVR's 140-day window
MAX_RETRIES        = 2        # retries after a 429
MAX_RETRY_WAIT     = 15.0     # seconds; keep requests under proxy timeouts

_locks: dict[str, asyncio.Lock] = {}


class PolygonError(Exception):
    """A Polygon/Massive request failed. `status` is a suitable HTTP status."""

    def __init__(self, status: int, message: str):
        super().__init__(message)
        self.status  = status
        self.message = message


def _headers() -> dict[str, str]:
    return {"Authorization": f"Bearer {POLYGON_API_KEY}"}


def _explain(resp: httpx.Response) -> PolygonError:
    try:
        body = resp.json()
        detail = body.get("message") or body.get("error") or body.get("status") or ""
    except ValueError:
        detail = resp.text[:200]

    code = resp.status_code
    if code == 401:
        msg = "Polygon rejected the API key. Check POLYGON_API_KEY in the Render environment settings."
    elif code == 403:
        msg = "Your Polygon/Massive plan does not include this data."
    elif code == 429:
        msg = "Polygon rate limit reached (free plan allows 5 requests per minute). Try again in a minute."
    else:
        msg = f"Polygon returned HTTP {code}."
    if detail:
        msg = f"{msg} ({detail})"
    return PolygonError(code if code in (401, 403, 404, 429) else 502, msg)


async def polygon_get(path_or_url: str, params: dict[str, Any] | None = None,
                      timeout: float = 15.0) -> dict[str, Any]:
    """GET a Polygon endpoint, retrying briefly on 429. Raises PolygonError."""
    if not POLYGON_API_KEY:
        raise PolygonError(503, "POLYGON_API_KEY is not set on the server.")

    url = path_or_url if path_or_url.startswith("http") else f"{POLYGON_BASE_URL}{path_or_url}"
    async with httpx.AsyncClient(timeout=timeout, headers=_headers()) as client:
        for attempt in range(MAX_RETRIES + 1):
            try:
                r = await client.get(url, params=params)
            except httpx.RequestError as exc:
                raise PolygonError(503, f"Could not reach Polygon: {type(exc).__name__}") from None

            if r.status_code == 429 and attempt < MAX_RETRIES:
                try:
                    wait = float(r.headers.get("Retry-After", ""))
                except ValueError:
                    wait = 5.0 * (attempt + 1)
                await asyncio.sleep(min(wait, MAX_RETRY_WAIT))
                continue
            if r.status_code >= 400:
                raise _explain(r)
            return r.json()
    raise PolygonError(429, "Polygon rate limit reached.")  # pragma: no cover


async def get_daily_bars(symbol: str) -> list[dict[str, Any]]:
    """
    Return ~200 calendar days of daily bars (ascending) for symbol.

    Cached for the shared cache TTL; concurrent callers for the same symbol
    wait on one request instead of each making their own.
    """
    symbol    = symbol.upper()
    cache_key = f"bars:{symbol}"
    cached = get_cached(cache_key)
    if cached is not None:
        return cached

    lock = _locks.setdefault(symbol, asyncio.Lock())
    async with lock:
        cached = get_cached(cache_key)
        if cached is not None:
            return cached

        today = datetime.today()
        start = (today - timedelta(days=BARS_LOOKBACK_DAYS)).strftime("%Y-%m-%d")
        end   = today.strftime("%Y-%m-%d")
        body = await polygon_get(
            f"/v2/aggs/ticker/{symbol}/range/1/day/{start}/{end}",
            params={"adjusted": "true", "sort": "asc", "limit": 5000},
        )
        bars = body.get("results") or []
        if not bars:
            raise PolygonError(404, f"Polygon returned no price data for {symbol}.")
        set_cached(cache_key, bars)
        return bars


async def get_daily_closes(symbol: str) -> list[float]:
    return [float(b["c"]) for b in await get_daily_bars(symbol)]
