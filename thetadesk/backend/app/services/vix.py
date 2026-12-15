"""
VIX level and term structure via Tradier, then Cboe, with yfinance as a
fallback (Yahoo rate-limits cloud hosts such as Render).
Term structure ratio = VIX / VIX3M.
< 1.0 = contango (normal, calm), > 1.0 = backwardation (fear spike).
"""

import asyncio
import yfinance as yf
from app.services import cboe, tradier
from app.services.cache import get_cached, set_cached


def _summarize(vix_level: float, vix3m_level: float) -> dict:
    term_structure = round(vix_level / vix3m_level, 3) if vix3m_level > 0 else 0.95

    return {
        "vix":            round(vix_level, 2),
        "vix3m":          round(vix3m_level, 2),
        "term_structure": term_structure,
        "contango":       term_structure < 1.0,
        "backwardation":  term_structure >= 1.0,
    }


def _fetch_vix_yf() -> dict:
    vix_hist  = yf.Ticker("^VIX").history(period="5d")
    vix3m_hist = yf.Ticker("^VIX3M").history(period="5d")
    if vix_hist.empty or vix3m_hist.empty:
        raise ValueError("Yahoo returned no VIX history")
    return _summarize(float(vix_hist["Close"].iloc[-1]), float(vix3m_hist["Close"].iloc[-1]))


async def _fetch_vix_cboe() -> dict:
    vix, vix3m = await asyncio.gather(
        cboe.get_index_price("_VIX"), cboe.get_index_price("_VIX3M"),
    )
    return _summarize(vix, vix3m)


async def _fetch_vix_tradier() -> dict:
    if not tradier.enabled():
        raise RuntimeError("TRADIER_API_TOKEN is not set")
    q = await tradier.get_quotes(["VIX", "VIX3M"])
    return _summarize(q["VIX"], q["VIX3M"])


async def get_vix_data() -> dict:
    cached = get_cached("vix:data")
    if cached:
        return cached
    result = None
    for source in (_fetch_vix_tradier, _fetch_vix_cboe):
        try:
            result = await source()
            break
        except Exception:
            continue
    if result is None:
        result = await asyncio.to_thread(_fetch_vix_yf)
    set_cached("vix:data", result)
    return result
