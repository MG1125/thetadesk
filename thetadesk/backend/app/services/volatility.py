import asyncio
import math
import httpx
import numpy as np
from datetime import datetime, timedelta
from polygon import RESTClient
from app.services.cache import get_cached, set_cached
from app.config import POLYGON_API_KEY

_POLYGON_BASE = "https://api.polygon.io"


def get_realized_volatility(symbol: str, window: int = 30) -> float:
    cache_key = f"rv:{symbol}:{window}"
    cached = get_cached(cache_key)
    if cached:
        return cached

    client = RESTClient(POLYGON_API_KEY)
    end_date = datetime.today().strftime("%Y-%m-%d")
    start_date = (datetime.today() - timedelta(days=window * 2)).strftime("%Y-%m-%d")

    aggs = client.get_aggs(
        ticker=symbol,
        multiplier=1,
        timespan="day",
        from_=start_date,
        to=end_date,
        limit=window + 10,
    )

    closes = [bar.close for bar in aggs][-window:]

    if len(closes) < 2:
        raise ValueError(f"Not enough price data for {symbol}")

    log_returns = np.diff(np.log(closes))
    rv = round(float(np.std(log_returns, ddof=1) * np.sqrt(252)), 4)

    set_cached(cache_key, rv)
    return rv


def get_implied_volatility(symbol: str) -> float:
    cache_key = f"iv:{symbol}"
    cached = get_cached(cache_key)
    if cached:
        return cached

    client = RESTClient(POLYGON_API_KEY)
    snapshot = client.get_snapshot_ticker("stocks", symbol)
    spot_price = snapshot.day.close

    options = client.list_snapshot_options_chain(
        underlying_asset=symbol,
        params={
            "contract_type": "call",
            "strike_price_gte": spot_price * 0.98,
            "strike_price_lte": spot_price * 1.02,
            "expiration_date_gte": (datetime.today() + timedelta(days=20)).strftime("%Y-%m-%d"),
            "expiration_date_lte": (datetime.today() + timedelta(days=45)).strftime("%Y-%m-%d"),
            "limit": 5,
        },
    )

    iv_values = [o.implied_volatility for o in options if o.greeks and o.implied_volatility]

    if not iv_values:
        raise ValueError(f"No IV data found for {symbol}")

    iv = round(float(np.mean(iv_values)), 4)
    set_cached(cache_key, iv)
    return iv


def get_rv_iv_spread(symbol: str) -> dict:
    rv = get_realized_volatility(symbol)
    iv = get_implied_volatility(symbol)
    spread = round(iv - rv, 4)

    if spread >= 0.08:
        score_mod, signal, edge = 15, "Strong vol premium — clear credit edge", True
    elif spread >= 0.04:
        score_mod, signal, edge = 8, "Moderate vol premium — credit edge present", True
    elif spread >= 0.00:
        score_mod, signal, edge = 2, "Minimal vol premium — edge is thin", True
    elif spread >= -0.04:
        score_mod, signal, edge = -8, "IV below realized vol — credit edge absent", False
    else:
        score_mod, signal, edge = -15, "IV well below realized vol — avoid credit strategies", False

    return {
        "symbol": symbol,
        "rv": rv,
        "iv": iv,
        "spread": spread,
        "edge": edge,
        "signal": signal,
        "score_mod": score_mod,
    }


# ── Async free-tier RV/IV spread (uses Polygon aggs, no options tier needed) ─

def _score_spread(spread: float) -> tuple[int, str, bool]:
    if spread >= 0.08:
        return 15, "Strong vol premium — clear credit edge", True
    if spread >= 0.04:
        return 8, "Moderate vol premium — credit edge present", True
    if spread >= 0.00:
        return 2, "Minimal vol premium — edge is thin", True
    if spread >= -0.04:
        return -8, "IV below realized vol — credit edge absent", False
    return -15, "IV well below realized vol — avoid credit strategies", False


async def get_rv_spread_simple(symbol: str, current_iv: float) -> dict:
    """Async RV/IV spread using Polygon daily aggs (free tier). Caller supplies IV."""
    cache_key = f"rv_simple:{symbol}"
    cached    = get_cached(cache_key)
    rv: float | None = cached["rv"] if cached else None

    if rv is None:
        today      = datetime.today()
        end_date   = today.strftime("%Y-%m-%d")
        start_date = (today - timedelta(days=60)).strftime("%Y-%m-%d")

        url = f"{_POLYGON_BASE}/v2/aggs/ticker/{symbol}/range/1/day/{start_date}/{end_date}"
        async with httpx.AsyncClient(timeout=12.0) as client:
            r = await client.get(url, params={"apiKey": POLYGON_API_KEY, "limit": 60, "sort": "asc"})
            r.raise_for_status()

        results = r.json().get("results") or []
        closes  = [bar["c"] for bar in results][-31:]

        if len(closes) < 2:
            return {"symbol": symbol, "rv": 0.0, "iv": current_iv,
                    "spread": 0.0, "edge": False,
                    "signal": "Insufficient data", "score_mod": 0}

        log_rets  = [math.log(closes[i + 1] / closes[i]) for i in range(len(closes) - 1)]
        mean_r    = sum(log_rets) / len(log_rets)
        variance  = sum((x - mean_r) ** 2 for x in log_rets) / (len(log_rets) - 1)
        rv        = round(math.sqrt(variance * 252), 4)
        set_cached(cache_key, {"rv": rv})

    spread             = round(current_iv - rv, 4)
    score_mod, signal, edge = _score_spread(spread)
    return {
        "symbol":    symbol,
        "rv":        rv,
        "iv":        current_iv,
        "spread":    spread,
        "edge":      edge,
        "signal":    signal,
        "score_mod": score_mod,
    }
