import asyncio
import json
import httpx
from datetime import date, timedelta
from pathlib import Path
from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel

from app.services.market_data import (
    get_stock_snapshot, get_options_chain_with_source,
    get_sparkline, compute_put_call_skew, check_earnings_flag,
)
from app.services.cache import get_cached, set_cached
from app.services.discovery import discover_setups
from app.services.ivr import get_iv_rank
from app.services.polygon_client import PolygonError
from app.services.regime import classify_regime, offline_regime
from app.services.volatility import get_rv_spread_simple

router = APIRouter()

_FIXTURES_DIR = Path(__file__).parent.parent.parent / "fixtures"


def _load_fixture(ticker: str) -> dict | None:
    """Load pre-generated fixture for ticker; roll forward any expired contracts."""
    path = _FIXTURES_DIR / f"{ticker.lower()}.json"
    if not path.exists():
        return None
    data  = json.loads(path.read_text())
    today = date.today()
    for c in data.get("contracts", []):
        exp = date.fromisoformat(c["expiration_date"])
        # Roll forward in 4-week steps until at least 25 DTE
        while (exp - today).days < 25:
            exp += timedelta(weeks=4)
        c["expiration_date"] = exp.isoformat()
        c["dte"]             = (exp - today).days
    return data


class ScanRequest(BaseModel):
    ticker: str


# Hardcoded SPY chain — used when ?mock=1 to bypass yfinance rate limits.
# Expiry June 19 2026 (46 DTE from 2026-05-04). Strikes/Greeks are realistic.
_MOCK_SCAN = {
    "ticker": "SPY",
    "price": 528.50,
    "change_pct": 0.42,
    "contracts": [
        # ── OTM Puts (bull setups) ────────────────────────────────────────────
        {
            "ticker": "SPY260619P00525000",
            "contract_type": "put",
            "expiration_date": "2026-06-19",
            "strike": 525.0,
            "dte": 46,
            "delta": -0.34,
            "theta": -0.062,
            "vega": 0.321,
            "gamma": 0.0041,
            "iv": 0.178,
            "bid": 3.50,
            "ask": 3.70,
            "volume": 3847,
            "open_interest": 12640,
            "underlying_price": 528.50,
        },
        {
            "ticker": "SPY260619P00520000",
            "contract_type": "put",
            "expiration_date": "2026-06-19",
            "strike": 520.0,
            "dte": 46,
            "delta": -0.26,
            "theta": -0.055,
            "vega": 0.298,
            "gamma": 0.0035,
            "iv": 0.183,
            "bid": 2.30,
            "ask": 2.50,
            "volume": 2214,
            "open_interest": 9870,
            "underlying_price": 528.50,
        },
        {
            "ticker": "SPY260619P00515000",
            "contract_type": "put",
            "expiration_date": "2026-06-19",
            "strike": 515.0,
            "dte": 46,
            "delta": -0.18,
            "theta": -0.044,
            "vega": 0.251,
            "gamma": 0.0026,
            "iv": 0.191,
            "bid": 1.45,
            "ask": 1.60,
            "volume": 1102,
            "open_interest": 6320,
            "underlying_price": 528.50,
        },
        {
            "ticker": "SPY260619P00510000",
            "contract_type": "put",
            "expiration_date": "2026-06-19",
            "strike": 510.0,
            "dte": 46,
            "delta": -0.12,
            "theta": -0.034,
            "vega": 0.198,
            "gamma": 0.0018,
            "iv": 0.198,
            "bid": 0.88,
            "ask": 0.98,
            "volume": 634,
            "open_interest": 4180,
            "underlying_price": 528.50,
        },
        # ── OTM Calls (bear setups) ───────────────────────────────────────────
        {
            "ticker": "SPY260619C00535000",
            "contract_type": "call",
            "expiration_date": "2026-06-19",
            "strike": 535.0,
            "dte": 46,
            "delta": 0.31,
            "theta": -0.064,
            "vega": 0.314,
            "gamma": 0.0039,
            "iv": 0.162,
            "bid": 3.20,
            "ask": 3.40,
            "volume": 2980,
            "open_interest": 8750,
            "underlying_price": 528.50,
        },
        {
            "ticker": "SPY260619C00540000",
            "contract_type": "call",
            "expiration_date": "2026-06-19",
            "strike": 540.0,
            "dte": 46,
            "delta": 0.21,
            "theta": -0.051,
            "vega": 0.262,
            "gamma": 0.0029,
            "iv": 0.168,
            "bid": 1.90,
            "ask": 2.05,
            "volume": 1547,
            "open_interest": 5960,
            "underlying_price": 528.50,
        },
        {
            "ticker": "SPY260619C00545000",
            "contract_type": "call",
            "expiration_date": "2026-06-19",
            "strike": 545.0,
            "dte": 46,
            "delta": 0.13,
            "theta": -0.038,
            "vega": 0.201,
            "gamma": 0.0019,
            "iv": 0.173,
            "bid": 1.05,
            "ask": 1.20,
            "volume": 788,
            "open_interest": 3340,
            "underlying_price": 528.50,
        },
    ],
}


@router.post("/scan")
async def scan(req: ScanRequest, mock: int = Query(default=0)):
    ticker = req.ticker.upper().strip()

    if mock:
        data = _load_fixture(ticker)
        if data is None:
            # Fallback to hardcoded SPY snapshot for unknown tickers
            data = dict(_MOCK_SCAN)
            data["sparkline"]       = [510.2, 515.8, 512.3, 518.9, 522.1, 519.4, 525.3, 528.1, 527.5, 528.5]
            data["ticker_ivr"]      = 62
            data["put_call_skew"]   = 1.13
            data["earnings_flag"]   = False
            data["rv_iv_score_mod"] = 8
        data["ticker"]            = ticker
        # Mock mode stays offline: use the fixture's regime if it has one,
        # otherwise the same defaults classify_regime falls back to.
        regime                    = data.get("regime") or offline_regime()
        data["regime"]            = regime
        data["discovered_setups"] = discover_setups(ticker, data["price"], data["contracts"], regime)
        return data

    cache_key = f"scan:{ticker}"
    cached = get_cached(cache_key)
    if cached:
        return cached

    try:
        snapshot, sparkline, regime = await asyncio.gather(
            get_stock_snapshot(ticker),
            get_sparkline(ticker),
            classify_regime(ticker),
        )
        contracts, chain_source = await get_options_chain_with_source(ticker, snapshot["price"])
        discovered = discover_setups(ticker, snapshot["price"], contracts, regime)
        skew       = compute_put_call_skew(contracts)

        avg_iv  = (
            sum(s.get("iv") or 0.18 for s in discovered) / len(discovered)
            if discovered else 0.18
        )
        max_dte = max((s.get("dte") or 45 for s in discovered), default=45)

        ivr_val, rv_iv, earnings_flag = await asyncio.gather(
            get_iv_rank(ticker, avg_iv),
            get_rv_spread_simple(ticker, avg_iv),
            check_earnings_flag(ticker, max_dte),
        )

        result = {
            "ticker":            ticker,
            "price":             snapshot["price"],
            "change_pct":        snapshot["change_pct"],
            "contracts":         contracts,
            "chain_source":      chain_source,
            "discovered_setups": discovered,
            "regime":            regime,
            "sparkline":         sparkline,
            "ticker_ivr":        ivr_val,
            "put_call_skew":     skew,
            "earnings_flag":     earnings_flag,
            "rv_iv_score_mod":   rv_iv.get("score_mod", 0),
        }
        set_cached(cache_key, result)
        return result
    except PolygonError as exc:
        raise HTTPException(status_code=exc.status, detail=f"Polygon API error: {exc.message}")
    except httpx.HTTPStatusError as exc:
        raise HTTPException(
            status_code=502,
            detail=f"Upstream error: HTTP {exc.response.status_code} from {exc.request.url.host}",
        )
    except httpx.RequestError as exc:
        raise HTTPException(status_code=503, detail=f"Network error: {exc}")
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"{type(exc).__name__}: {exc}")
