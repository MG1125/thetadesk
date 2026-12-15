from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import List

from app.services.scorer import batch_score_setups
from app.services.volatility import get_rv_iv_spread

router = APIRouter()


class SetupItem(BaseModel):
    symbol: str
    strategy: str
    delta: float
    ivr: float
    prob: float
    dte: int
    credit: float
    maxLoss: float
    strikes: str = ""
    expiry: str = ""


class SetupBatch(BaseModel):
    setups: List[SetupItem]


@router.post("/score-batch")
async def score_batch(body: SetupBatch):
    try:
        setups_dict = [s.dict() for s in body.setups]
        scores = await batch_score_setups(setups_dict)
        return {"scores": scores}
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


@router.get("/volatility/{symbol}")
async def volatility(symbol: str):
    try:
        data = await get_rv_iv_spread(symbol.upper())
        return data
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))
