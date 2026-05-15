"""
Market data service.

Price:         Polygon.io /v2/aggs (works on free tier, no rate limit issues)
Options chain: yfinance  (Greek-enriched via Black-Scholes from market IV)

Upgrade path: once Polygon account reaches "Options Starter", swap the
options fetch to polygon.py — pre-computed exchange Greeks, no rate limits.
"""

from __future__ import annotations

import asyncio
import math
import time
from datetime import date, datetime, timedelta
from typing import Any

import httpx
import yfinance as yf
from yfinance.exceptions import YFRateLimitError

from app.config import POLYGON_API_KEY
from app.services.cache import get_cached, set_cached

POLYGON_BASE  = "https://api.polygon.io"
RISK_FREE     = 0.045   # approximate 10-year treasury yield
YF_CACHE_TTL  = 300     # seconds — avoid re-hitting Yahoo for same ticker


# ── Simple TTL cache ─────────────────────────────────────────────────────────

_yf_cache: dict[str, tuple[float, list[dict]]] = {}


def _cache_get(key: str) -> list[dict] | None:
    entry = _yf_cache.get(key)
    if entry and time.monotonic() - entry[0] < YF_CACHE_TTL:
        return entry[1]
    return None


def _cache_set(key: str, data: list[dict]) -> None:
    _yf_cache[key] = (time.monotonic(), data)


# ── Black-Scholes Greeks ─────────────────────────────────────────────────────

def _phi(x: float) -> float:
    return math.exp(-0.5 * x * x) / math.sqrt(2 * math.pi)


def _cdf(x: float) -> float:
    return (1.0 + math.erf(x / math.sqrt(2.0))) / 2.0


def _bs_greeks(
    S: float, K: float, T: float, r: float, sigma: float, option_type: str
) -> dict[str, float]:
    """Delta, gamma, theta (per day), vega (per 1% IV)."""
    if T <= 0 or sigma <= 0 or S <= 0 or K <= 0:
        return {"delta": 0.0, "gamma": 0.0, "theta": 0.0, "vega": 0.0}

    d1 = (math.log(S / K) + (r + 0.5 * sigma**2) * T) / (sigma * math.sqrt(T))
    d2 = d1 - sigma * math.sqrt(T)
    phi1 = _phi(d1)
    disc = math.exp(-r * T)

    if option_type == "call":
        delta = _cdf(d1)
        theta = (
            -(S * phi1 * sigma) / (2.0 * math.sqrt(T))
            - r * K * disc * _cdf(d2)
        ) / 365.0
    else:
        delta = _cdf(d1) - 1.0
        theta = (
            -(S * phi1 * sigma) / (2.0 * math.sqrt(T))
            + r * K * disc * _cdf(-d2)
        ) / 365.0

    gamma = phi1 / (S * sigma * math.sqrt(T))
    vega  = S * phi1 * math.sqrt(T) / 100.0

    return {
        "delta": round(delta, 4),
        "gamma": round(gamma, 6),
        "theta": round(theta, 4),
        "vega":  round(vega, 4),
    }


# ── Helpers ──────────────────────────────────────────────────────────────────

def _safe_float(val: Any) -> float | None:
    try:
        f = float(val)
        return None if (math.isnan(f) or math.isinf(f)) else f
    except (TypeError, ValueError):
        return None


def _safe_int(val: Any) -> int | None:
    f = _safe_float(val)
    return None if f is None else int(f)


# ── Stock price via Polygon aggregates (free tier) ───────────────────────────

async def get_stock_snapshot(ticker: str) -> dict[str, Any]:
    """
    Use Polygon prev-close aggregate — available on every plan, no rate limit.
    Returns: { price, change_pct }
    """
    url = f"{POLYGON_BASE}/v2/aggs/ticker/{ticker.upper()}/prev"
    async with httpx.AsyncClient(timeout=10.0) as client:
        r = await client.get(url, params={"apiKey": POLYGON_API_KEY})
        r.raise_for_status()

    results = r.json().get("results") or []
    if not results:
        raise ValueError(f"No aggregate data for {ticker}")

    bar = results[0]
    close = float(bar["c"])
    open_ = float(bar["o"])
    change_pct = (close - open_) / open_ * 100.0 if open_ else 0.0
    return {"price": round(close, 2), "change_pct": round(change_pct, 4)}


# ── Options chain via yfinance + Black-Scholes ────────────────────────────────

def _sync_options_chain(ticker: str, current_price: float) -> list[dict[str, Any]]:
    today     = date.today()
    min_exp   = today + timedelta(days=25)
    max_exp   = today + timedelta(days=50)
    strike_lo = current_price * 0.90
    strike_hi = current_price * 1.10

    tk           = yf.Ticker(ticker)
    expirations  = tk.options or ()
    valid_exps   = [e for e in expirations if min_exp <= date.fromisoformat(e) <= max_exp]

    contracts: list[dict[str, Any]] = []

    for exp_str in valid_exps:
        dte = (date.fromisoformat(exp_str) - today).days
        T   = dte / 365.0

        try:
            chain = tk.option_chain(exp_str)
        except Exception:
            continue

        for df, contract_type in (
            (chain.puts, "put"),
            (chain.calls, "call"),
        ):
            sub = df[
                (df["strike"] >= strike_lo) & (df["strike"] <= strike_hi)
            ]
            for _, row in sub.iterrows():
                strike = _safe_float(row["strike"])
                bid    = _safe_float(row["bid"])
                ask    = _safe_float(row["ask"])
                iv     = _safe_float(row["impliedVolatility"])

                if strike is None:
                    continue

                greeks: dict[str, float] = {}
                if iv and iv > 0:
                    greeks = _bs_greeks(
                        current_price, strike, T, RISK_FREE, iv, contract_type
                    )

                contracts.append({
                    "ticker":           str(row.get("contractSymbol", "")),
                    "contract_type":    contract_type,
                    "expiration_date":  exp_str,
                    "strike":           strike,
                    "dte":              dte,
                    "delta":            greeks.get("delta"),
                    "theta":            greeks.get("theta"),
                    "vega":             greeks.get("vega"),
                    "gamma":            greeks.get("gamma"),
                    "iv":               iv,
                    "bid":              bid if (bid is not None and bid > 0) else None,
                    "ask":              ask if (ask is not None and ask > 0) else None,
                    "volume":           _safe_int(row.get("volume")),
                    "open_interest":    _safe_int(row.get("openInterest")),
                    "underlying_price": current_price,
                })

    return sorted(
        contracts, key=lambda c: (c["expiration_date"], c["strike"] or 0)
    )


def _fetch_options_with_retry(ticker: str, current_price: float) -> list[dict[str, Any]]:
    """Retries on YFRateLimitError with exponential backoff."""
    for attempt in range(3):
        try:
            return _sync_options_chain(ticker, current_price)
        except YFRateLimitError:
            if attempt == 2:
                raise
            time.sleep(10 * (2 ** attempt))   # 10s, 20s
    raise RuntimeError("unreachable")


async def get_options_chain(
    ticker: str, current_price: float
) -> list[dict[str, Any]]:
    """Return cached chain if fresh; otherwise fetch with retry."""
    cache_key = f"{ticker}:{round(current_price, 0)}"
    cached = _cache_get(cache_key)
    if cached is not None:
        return cached

    result = await asyncio.to_thread(
        _fetch_options_with_retry, ticker.upper(), current_price
    )
    _cache_set(cache_key, result)
    return result


# ── Sparkline: last N daily closes from Polygon aggs ─────────────────────────

async def get_sparkline(ticker: str, days: int = 10) -> list[float]:
    cache_key = f"sparkline:{ticker}"
    cached = get_cached(cache_key)
    if cached is not None:
        return cached

    today      = datetime.today()
    end_date   = today.strftime("%Y-%m-%d")
    start_date = (today - timedelta(days=days * 2 + 5)).strftime("%Y-%m-%d")

    url = f"{POLYGON_BASE}/v2/aggs/ticker/{ticker.upper()}/range/1/day/{start_date}/{end_date}"
    async with httpx.AsyncClient(timeout=10.0) as client:
        r = await client.get(url, params={"apiKey": POLYGON_API_KEY, "limit": days + 15, "sort": "asc"})
        r.raise_for_status()

    results = r.json().get("results") or []
    closes  = [round(bar["c"], 2) for bar in results][-days:]
    set_cached(cache_key, closes)
    return closes


# ── Put / Call skew at equal-delta wings ─────────────────────────────────────

def compute_put_call_skew(contracts: list[dict]) -> float | None:
    """OTM put IV / OTM call IV at similar absolute delta.  >1 = put premium (fear)."""
    otm_puts = sorted(
        [c for c in contracts
         if c.get("contract_type") == "put"
         and c.get("delta") and -0.30 <= c["delta"] <= -0.15
         and c.get("iv")],
        key=lambda c: abs(c["delta"] - (-0.25)),
    )
    otm_calls = sorted(
        [c for c in contracts
         if c.get("contract_type") == "call"
         and c.get("delta") and 0.15 <= c["delta"] <= 0.30
         and c.get("iv")],
        key=lambda c: abs(c["delta"] - 0.25),
    )
    if not otm_puts or not otm_calls:
        return None
    return round(otm_puts[0]["iv"] / otm_calls[0]["iv"], 3)


# ── Earnings detection via yfinance calendar ──────────────────────────────────

def _sync_check_earnings(ticker: str, max_dte: int) -> bool:
    try:
        tk  = yf.Ticker(ticker)
        cal = tk.calendar
        if not cal:
            return False

        if isinstance(cal, dict):
            dates = cal.get("Earnings Date", [])
        elif hasattr(cal, "index") and "Earnings Date" in cal.index:
            col   = cal.loc["Earnings Date"]
            dates = [col.iloc[0]] if hasattr(col, "iloc") else [col]
        elif hasattr(cal, "columns") and "Earnings Date" in cal.columns:
            dates = list(cal["Earnings Date"])
        else:
            return False

        today = date.today()
        for ed in dates:
            if hasattr(ed, "date"):
                ed = ed.date()
            elif isinstance(ed, str):
                try:
                    ed = date.fromisoformat(ed[:10])
                except ValueError:
                    continue
            try:
                if 0 <= (ed - today).days <= max_dte:
                    return True
            except Exception:
                continue
        return False
    except Exception:
        return False


async def check_earnings_flag(ticker: str, max_dte: int = 60) -> bool:
    """True if an earnings event is within max_dte days."""
    return await asyncio.to_thread(_sync_check_earnings, ticker, max_dte)
