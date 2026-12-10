import os

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes.scan import router as scan_router
from app.api.routes.thesis import router as thesis_router
from app.api.routes.score import router as score_router
from app.api.routes.regime import router as regime_router
from app.api.routes.report import router as report_router

app = FastAPI(title="ThetaDesk API", version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=os.getenv("CORS_ORIGINS", "http://localhost:3000").split(","),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(scan_router, prefix="/api")
app.include_router(thesis_router, prefix="/api")
app.include_router(score_router, prefix="/api")
app.include_router(regime_router, prefix="/api")
app.include_router(report_router, prefix="/api")


@app.get("/health")
async def health():
    return {"status": "ok"}
