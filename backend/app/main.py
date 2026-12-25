
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text

from app.api.catalogue import router as catalogue_router
from app.api.chat import router as chat_router
from app.api.commerce import router as commerce_router
from app.core.config import settings
from app.core.database import _engine


def _parse_cors_origins(raw: str) -> list[str]:
    return [origin.strip() for origin in raw.split(",") if origin.strip()]


# Create the FastAPI application
app = FastAPI(
    title=settings.app_name,
    description="Food discovery and intelligence API",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=_parse_cors_origins(settings.cors_origins),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(catalogue_router)
app.include_router(commerce_router)
app.include_router(chat_router)


# First API endpoint
@app.get("/health")
async def health_check():
    return {
        "status": "healthy",
        "project": "Twiggy Genie"
    }


@app.get("/ready")
async def readiness():
    if not settings.database_url:
        return {"status": "degraded", "database": "not_configured", "catalogue": "synthetic_dataset"}
    try:
        assert _engine is not None
        async with _engine.connect() as connection:
            await connection.execute(text("SELECT 1"))
    except Exception:
        return {"status": "degraded", "database": "unavailable", "catalogue": "synthetic_dataset"}
    return {"status": "ready", "database": "available", "catalogue": "synthetic_dataset"}
