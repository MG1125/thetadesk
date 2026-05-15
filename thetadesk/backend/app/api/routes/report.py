from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import Any

from app.services.report_service import generate_report

router = APIRouter()


class ReportRequest(BaseModel):
    trade:  dict[str, Any]
    regime: dict[str, Any] | None = None
    rv_iv:  dict[str, Any] | None = None


@router.post("/report")
async def report(req: ReportRequest):
    try:
        result = await generate_report(req.trade, req.regime, req.rv_iv)
        return result
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))
