import math
from app.services.cache import get_cached, set_cached
from app.services.polygon_client import get_daily_closes



async def get_rv_iv_spread(symbol: str) -> dict:
    """
    30-day realized vol vs near-the-money implied vol (25-50 DTE calls).
    RV comes from the shared Polygon daily bars; IV from the options chain
    (Polygon snapshot, Cboe or yfinance, whichever works).
    """
    # Imported here to avoid a circular import (market_data imports polygon).
    from app.services.market_data import get_options_chain, get_stock_snapshot

    snapshot  = await get_stock_snapshot(symbol)
    spot      = snapshot["price"]
    contracts = await get_options_chain(symbol, spot)
    atm = sorted(
        (c for c in contracts
         if c.get("contract_type") == "call" and c.get("iv") and c.get("strike")
         and abs(c["strike"] - spot) / spot <= 0.02),
        key=lambda c: abs(c["strike"] - spot),
    )[:5]
    if not atm:
        raise ValueError(f"No near-the-money IV found for {symbol}")
    iv = round(sum(c["iv"] for c in atm) / len(atm), 4)

    return await get_rv_spread_simple(symbol, iv) | {"iv": iv}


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
        closes = (await get_daily_closes(symbol))[-31:]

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
