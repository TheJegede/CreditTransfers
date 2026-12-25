from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException
from sqlalchemy import text

import app.models  # noqa: F401 — registers all models with Base.metadata
from app.api.v1.transcripts import router as transcripts_router
from app.db.session import engine


@asynccontextmanager
async def lifespan(app: FastAPI):
    yield
    await engine.dispose()


app = FastAPI(
    title="Transfer Credit AI",
    version="0.1.0",
    description="AI-powered transfer credit evaluation system",
    lifespan=lifespan,
)

app.include_router(transcripts_router, prefix="/api/v1")


@app.get("/ping")
async def ping():
    return {"status": "ok"}


@app.get("/health")
async def health():
    try:
        async with engine.connect() as conn:
            await conn.execute(text("SELECT 1"))
    except Exception as exc:
        raise HTTPException(status_code=503, detail="Database is unavailable") from exc
    return {"status": "ok", "db": "connected"}
