"""
Market data service.

Price:         Polygon.io daily aggs via polygon_client (one cached call per ticker)
Options chain: Polygon snapshot if the plan allows, else Tradier, else Cboe,
               else yfinance (Greeks via Black-Scholes from market IV)

Upgrade path: once Polygon account reaches "Options Starter", swap the
options fetch to polygon.py — pre-computed exchange Greeks, no rate limits.
"""

from __future__ import annotations

import asyncio
import math
import time
from datetime import date, timedelta
from typing import Any

import yfinance as yf

from app.services import cboe, tradier
from app.services import polygon as polygon_options
from app.services.polygon_client import PolygonError, get_daily_closes

RISK_FREE     = 0.045   # approximate 10-year treasury yield
YF_CACHE_TTL  = 300     # seconds — avoid re-hitting Yahoo for same ticker


# ── Simple TTL cache ─────────────────────────────────────────────────────────

_yf_cache: dict[str, tuple[float, Any]] = {}


def _cache_get(key: str) -> Any:
    entry = _yf_cache.get(key)
    if entry and time.monotonic() - entry[0] < YF_CACHE_TTL:
        return entry[1]
    return None


def _cache_set(key: str, data: Any) -> None:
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
    Latest daily close and close-to-close % change, from the shared daily
    bars (one Polygon request per ticker per cache window).
    Returns: { price, change_pct }
    """
    closes = await get_daily_closes(ticker)
    close  = closes[-1]
    prev   = closes[-2] if len(closes) > 1 else close
    change_pct = (close - prev) / prev * 100.0 if prev else 0.0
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


def _fetch_yf_chain(ticker: str, current_price: float) -> list[dict[str, Any]]:
    """Last-resort source. One attempt: Yahoo often rate-limits cloud hosts."""
    return _sync_options_chain(ticker, current_price)


# Polygon's options snapshot needs a paid options plan. Once it answers 403
# we skip it for a while instead of spending the 5-per-minute budget on it.
_POLYGON_OPTIONS_RETRY_AFTER = 6 * 3600
_polygon_options_denied_at: float | None = None


async def _chain_from_polygon(ticker: str, current_price: float) -> list[dict[str, Any]]:
    global _polygon_options_denied_at
    if (_polygon_options_denied_at is not None
            and time.monotonic() - _polygon_options_denied_at < _POLYGON_OPTIONS_RETRY_AFTER):
        raise RuntimeError("plan has no options snapshot access (skipped)")
    try:
        contracts = await polygon_options.get_options_chain(ticker, current_price)
    except PolygonError as exc:
        if exc.status == 403:
            _polygon_options_denied_at = time.monotonic()
        raise
    # Lower tiers can return contracts without IV; that's not usable here.
    if not any(c.get("iv") for c in contracts):
        raise RuntimeError("no IV in Polygon snapshot")
    return contracts


def _with_greeks(rows: list[dict[str, Any]], current_price: float) -> list[dict[str, Any]]:
    """Add Black-Scholes Greeks (from each row's IV) and the underlying price."""
    contracts: list[dict[str, Any]] = []
    for row in rows:
        iv = row["iv"]
        greeks = (
            _bs_greeks(current_price, row["strike"], row["dte"] / 365.0,
                       RISK_FREE, iv, row["contract_type"])
            if iv else {}
        )
        contracts.append({
            **row,
            "delta": greeks.get("delta"),
            "theta": greeks.get("theta"),
            "vega":  greeks.get("vega"),
            "gamma": greeks.get("gamma"),
            "underlying_price": current_price,
        })
    if not contracts:
        raise RuntimeError("no contracts in the 25-50 DTE window")
    return sorted(contracts, key=lambda c: (c["expiration_date"], c["strike"] or 0))


async def _chain_from_tradier(ticker: str, current_price: float) -> list[dict[str, Any]]:
    if not tradier.enabled():
        raise RuntimeError("TRADIER_API_TOKEN is not set (skipped)")
    rows = await tradier.get_chain_rows(
        ticker, current_price, 25, 50, current_price * 0.90, current_price * 1.10, RISK_FREE,
    )
    return _with_greeks(rows, current_price)


async def _chain_from_cboe(ticker: str, current_price: float) -> list[dict[str, Any]]:
    rows = await cboe.get_chain_rows(
        ticker, 25, 50, current_price * 0.90, current_price * 1.10,
    )
    return _with_greeks(rows, current_price)


async def get_options_chain_with_source(
    ticker: str, current_price: float
) -> tuple[list[dict[str, Any]], str]:
    """
    Options chain from the first source that works:
    Polygon snapshot (paid options plan) -> Tradier (token set) ->
    Cboe delayed quotes -> yfinance. Cboe and Yahoo block most cloud hosts.
    Returns (contracts, source name).
    """
    ticker    = ticker.upper()
    cache_key = f"{ticker}:{round(current_price, 0)}"
    cached = _cache_get(cache_key)
    if cached is not None:
        return cached[0], cached[1]

    async def _yf(t: str, p: float) -> list[dict[str, Any]]:
        return await asyncio.to_thread(_fetch_yf_chain, t, p)

    failures: list[str] = []
    for name, fetch in (("polygon", _chain_from_polygon),
                        ("tradier", _chain_from_tradier),
                        ("cboe", _chain_from_cboe),
                        ("yfinance", _yf)):
        try:
            contracts = await fetch(ticker, current_price)
        except Exception as exc:  # try the next source
            failures.append(f"{name}: {type(exc).__name__}: {exc}")
            continue
        if contracts:
            _cache_set(cache_key, (contracts, name))
            return contracts, name
        failures.append(f"{name}: empty chain")

    raise RuntimeError("No options data source worked. " + " | ".join(failures))


async def get_options_chain(
    ticker: str, current_price: float
) -> list[dict[str, Any]]:
    contracts, _ = await get_options_chain_with_source(ticker, current_price)
    return contracts


# ── Sparkline: last N daily closes from Polygon aggs ─────────────────────────

async def get_sparkline(ticker: str, days: int = 10) -> list[float]:
    closes = await get_daily_closes(ticker)
    return [round(c, 2) for c in closes[-days:]]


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


# ETFs have no earnings. Skipping them avoids a Yahoo request per scan.
_NO_EARNINGS = {
    "SPY", "QQQ", "IWM", "DIA", "GLD", "SLV", "TLT", "IEF", "HYG", "LQD",
    "EEM", "EFA", "FXI", "SMH", "ARKK", "USO", "UNG", "VXX", "UVXY", "KRE",
    "XLB", "XLC", "XLE", "XLF", "XLI", "XLK", "XLP", "XLRE", "XLU", "XLV", "XLY",
}


async def check_earnings_flag(ticker: str, max_dte: int = 60) -> bool:
    """True if an earnings event is within max_dte days."""
    if ticker.upper() in _NO_EARNINGS:
        return False
    return await asyncio.to_thread(_sync_check_earnings, ticker, max_dte)
