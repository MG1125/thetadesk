"""
Real IV Rank — percentile of current IV within the 90-day historical RV range.

We approximate the 52-week IV range using rolling 21-day realized vol computed
from Polygon daily OHLCV (free-tier endpoint). Current IV comes from the scan.
"""

from __future__ import annotations

import numpy as np

from app.services.polygon_client import get_daily_closes
from app.services.cache import get_cached, set_cached


async def _fetch_rv_range(symbol: str) -> tuple[float, float]:
    """Return (rv_min, rv_max) over the last 90 trading days."""
    cache_key = f"rv_range:{symbol}"
    cached = get_cached(cache_key)
    if cached:
        return cached

    closes = np.array(await get_daily_closes(symbol), dtype=float)

    if len(closes) < 30:
        return 0.10, 0.40  # fallback range

    log_returns = np.diff(np.log(closes))

    rv_series = [
        float(np.std(log_returns[i - 21:i], ddof=1) * np.sqrt(252))
        for i in range(21, len(log_returns) + 1)
    ]

    rv_min = float(min(rv_series))
    rv_max = float(max(rv_series))
    set_cached(cache_key, (rv_min, rv_max))
    return rv_min, rv_max


async def get_iv_rank(symbol: str, current_iv: float) -> int:
    """Return IV Rank 0-100 for the given symbol and current IV."""
    try:
        rv_min, rv_max = await _fetch_rv_range(symbol)
        if rv_max <= rv_min:
            return 50
        ivr = (current_iv - rv_min) / (rv_max - rv_min) * 100
        return int(min(max(round(ivr), 0), 100))
    except Exception:
        return 50
