"""
Market Regime Detector.

Classifies current market conditions using:
  - VIX level + term structure
  - RV/IV spread (passed in from volatility.py)
  - Price vs 50-day MA

Each regime maps to an optimal strategy set and strategies to avoid.
"""

from __future__ import annotations

import asyncio
import httpx
from datetime import datetime, timedelta

from app.config import POLYGON_API_KEY
from app.services.cache import get_cached, set_cached
from app.services.vix import get_vix_data

_BASE = "https://api.polygon.io"

REGIME_MAP: dict[str, dict] = {
    "HIGH_VOL_FEAR": {
        "label":    "High Vol / Fear",
        "optimal":  ["Put Credit Spread", "Iron Condor"],
        "avoid":    ["Long Call", "Long Put", "Bull Debit Spread", "Bear Debit Spread"],
        "description": "Fear spike — IV rich, but real tail risk. Wide-wing defined-risk spreads only.",
        "color":    "red",
    },
    "LOW_VOL_GRIND": {
        "label":    "Low Vol Grind",
        "optimal":  ["Bull Debit Spread", "Bear Debit Spread"],
        "avoid":    ["Put Credit Spread", "Call Credit Spread", "Iron Condor", "Cash-Secured Put"],
        "description": "IV compressed — premium is thin. Debit spreads and calendars outperform credit strategies.",
        "color":    "amber",
    },
    "TRENDING_BULL": {
        "label":    "Trending Bull",
        "optimal":  ["Cash-Secured Put", "Put Credit Spread", "Short Put"],
        "avoid":    ["Call Credit Spread", "Bear Debit Spread"],
        "description": "Bullish momentum — sell puts into strength, collect premium on dips.",
        "color":    "green",
    },
    "TRENDING_BEAR": {
        "label":    "Trending Bear",
        "optimal":  ["Call Credit Spread"],
        "avoid":    ["Cash-Secured Put", "Put Credit Spread", "Short Put"],
        "description": "Downtrend — sell calls into resistance. Avoid selling puts into falling knives.",
        "color":    "red",
    },
    "MEAN_REVERTING": {
        "label":    "Mean Reverting",
        "optimal":  ["Iron Condor", "Put Credit Spread", "Call Credit Spread"],
        "avoid":    ["Bull Debit Spread", "Bear Debit Spread"],
        "description": "Range-bound — iron condors and neutral credit spreads capture time decay efficiently.",
        "color":    "blue",
    },
    "TRANSITIONAL": {
        "label":    "Transitional",
        "optimal":  ["Put Credit Spread"],
        "avoid":    ["Iron Condor", "Short Put"],
        "description": "Unclear regime — reduce size, stick to defined-risk structures with extra cushion.",
        "color":    "amber",
    },
}


async def _get_price_vs_ma50(symbol: str) -> float:
    """Return (price - MA50) / MA50 as a decimal. Positive = above MA."""
    cache_key = f"ma50:{symbol}"
    cached = get_cached(cache_key)
    if cached is not None:
        return cached

    today = datetime.today()
    start = (today - timedelta(days=80)).strftime("%Y-%m-%d")
    end   = today.strftime("%Y-%m-%d")
    url   = f"{_BASE}/v2/aggs/ticker/{symbol}/range/1/day/{start}/{end}"

    async with httpx.AsyncClient(timeout=15.0) as client:
        r = await client.get(url, params={"apiKey": POLYGON_API_KEY, "limit": 80})
        r.raise_for_status()

    results = r.json().get("results", [])
    closes  = [bar["c"] for bar in results]

    if len(closes) < 50:
        return 0.0

    ma50    = sum(closes[-50:]) / 50
    current = closes[-1]
    ratio   = (current - ma50) / ma50

    set_cached(cache_key, ratio)
    return ratio


def _classify(vix: float, term_structure: float, price_vs_ma50: float, rv_iv_spread: float) -> str:
    if vix >= 28:
        return "HIGH_VOL_FEAR"
    if vix <= 15 and term_structure < 0.92:
        return "LOW_VOL_GRIND"
    if price_vs_ma50 > 0.04:
        return "TRENDING_BULL"
    if price_vs_ma50 < -0.04:
        return "TRENDING_BEAR"
    if abs(price_vs_ma50) <= 0.025 and vix < 22:
        return "MEAN_REVERTING"
    return "TRANSITIONAL"


_FALLBACK_VIX = {"vix": 18.0, "vix3m": 19.0, "term_structure": 0.95, "contango": True}


def build_regime(vix_data: dict, price_vs_ma50: float, rv_iv_spread: float = 0.0) -> dict:
    """Classify from already-fetched inputs and return the API regime payload."""
    vix            = vix_data.get("vix", 18.0)
    term_structure = vix_data.get("term_structure", 0.95)
    regime_key     = _classify(vix, term_structure, price_vs_ma50, rv_iv_spread)
    info           = REGIME_MAP[regime_key]

    return {
        "regime":             regime_key,
        "label":              info["label"],
        "color":              info["color"],
        "description":        info["description"],
        "optimal_strategies": info["optimal"],
        "avoid_strategies":   info["avoid"],
        "inputs": {
            "vix":            vix,
            "vix3m":          vix_data.get("vix3m", 19.0),
            "term_structure": term_structure,
            "contango":       vix_data.get("contango", True),
            "price_vs_ma50":  round(price_vs_ma50 * 100, 2),
            "rv_iv_spread":   rv_iv_spread,
        },
    }


def offline_regime() -> dict:
    """Regime built from the same defaults used when live data is unavailable."""
    return build_regime(_FALLBACK_VIX, 0.0)


async def classify_regime(symbol: str, rv_iv_spread: float = 0.0) -> dict:
    cache_key = f"regime:{symbol}"
    cached = get_cached(cache_key)
    if cached:
        return cached

    vix_data, price_vs_ma50 = await asyncio.gather(
        get_vix_data(),
        _get_price_vs_ma50(symbol),
        return_exceptions=True,
    )

    if isinstance(vix_data, Exception):
        vix_data = _FALLBACK_VIX
    if isinstance(price_vs_ma50, Exception):
        price_vs_ma50 = 0.0

    result = build_regime(vix_data, price_vs_ma50, rv_iv_spread)
    set_cached(cache_key, result)
    return result
