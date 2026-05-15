from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from app.services.claude_service import generate_thesis

router = APIRouter()


class ThesisRequest(BaseModel):
    sym: str
    strategy: str
    bias: str
    price: float
    strikes: str
    expiry: str
    dte: int
    credit: float
    maxGain: int
    maxLoss: int
    prob: int
    ivr: int
    iv: float
    delta: float
    theta: float
    vega: float
    gamma: float
    be: str
    open_interest: int | None = None
    volume: int | None = None


@router.post("/thesis")
async def thesis(req: ThesisRequest):
    try:
        result = await generate_thesis(req.model_dump())
        return result
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))
