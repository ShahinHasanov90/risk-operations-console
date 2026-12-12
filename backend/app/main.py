from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.analytics import router as analytics_router
from app.api.risk import router as risk_router
from app.api.trades import router as trades_router
from app.config import get_settings
from app.db import engine
from app.models import Base

settings = get_settings()

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Create database tables on startup and dispose engine on shutdown."""
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield
    await engine.dispose()


app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description="REST API for customs trade analytics, risk scoring, and anomaly detection.",
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


app.include_router(trades_router, prefix="/api/v1/trades", tags=["Trades"])
app.include_router(analytics_router, prefix="/api/v1/analytics", tags=["Analytics"])
app.include_router(risk_router, prefix="/api/v1/risk", tags=["Risk"])


@app.get("/health", tags=["System"])
async def health_check():
    return {"status": "healthy", "version": settings.app_version}
