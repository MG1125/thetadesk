"""
VIX level and term structure via yfinance.
Term structure ratio = VIX / VIX3M.
< 1.0 = contango (normal, calm), > 1.0 = backwardation (fear spike).
"""

import asyncio
import yfinance as yf
from app.services.cache import get_cached, set_cached


def _fetch_vix() -> dict:
    vix_hist  = yf.Ticker("^VIX").history(period="5d")
    vix3m_hist = yf.Ticker("^VIX3M").history(period="5d")

    vix_level  = float(vix_hist["Close"].iloc[-1])  if not vix_hist.empty  else 18.0
    vix3m_level = float(vix3m_hist["Close"].iloc[-1]) if not vix3m_hist.empty else 19.0

    term_structure = round(vix_level / vix3m_level, 3) if vix3m_level > 0 else 0.95

    return {
        "vix":            round(vix_level, 2),
        "vix3m":          round(vix3m_level, 2),
        "term_structure": term_structure,
        "contango":       term_structure < 1.0,
        "backwardation":  term_structure >= 1.0,
    }


async def get_vix_data() -> dict:
    cached = get_cached("vix:data")
    if cached:
        return cached
    result = await asyncio.to_thread(_fetch_vix)
    set_cached("vix:data", result)
    return result
