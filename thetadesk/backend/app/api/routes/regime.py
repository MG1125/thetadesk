from fastapi import APIRouter, HTTPException
import asyncio

from app.services.regime import classify_regime
from app.services.ivr import get_iv_rank
from app.services.polygon_client import PolygonError

router = APIRouter()


@router.get("/regime/{symbol}")
async def regime(symbol: str, current_iv: float = 0.18):
    sym = symbol.upper()
    try:
        regime_data, ivr = await asyncio.gather(
            classify_regime(sym),
            get_iv_rank(sym, current_iv),
            return_exceptions=True,
        )
        if isinstance(regime_data, Exception):
            raise regime_data
        result = dict(regime_data)
        result["ivr"] = ivr if not isinstance(ivr, Exception) else 50
        return result
    except PolygonError as exc:
        raise HTTPException(status_code=exc.status, detail=f"Polygon API error: {exc.message}")
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))
