
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text
from mcp.server.transport_security import TransportSecuritySettings

from app.api.auth import router as auth_router
from app.api.catalogue import router as catalogue_router
from app.api.chat import router as chat_router
from app.api.commerce import router as commerce_router
from app.core.config import settings
from app.core.database import _engine, dispose_engine
from app.mcp import mcp as mcp_server


def _parse_cors_origins(raw: str) -> list[str]:
    return [origin.strip() for origin in raw.split(",") if origin.strip()]


_mcp_http_app = mcp_server.streamable_http_app(
    streamable_http_path="/",
    stateless_http=True,
    json_response=True,
    transport_security=TransportSecuritySettings(
        enable_dns_rebinding_protection=True,
        allowed_hosts=["twiggy-genie-api-f1gi.onrender.com", "twiggy-genie-api-f1gi.onrender.com:*"],
        allowed_origins=["https://twiggy-genie-food-ai.vercel.app"],
    ),
)


@asynccontextmanager
async def _lifespan(_app: FastAPI):
    async with mcp_server.session_manager.run():
        try:
            yield
        finally:
            await dispose_engine()


# Create the FastAPI application
app = FastAPI(
    title=settings.app_name,
    description="Food discovery and intelligence API",
    version="1.0.0",
    lifespan=_lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=_parse_cors_origins(settings.cors_origins),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth_router)
app.include_router(catalogue_router)
app.include_router(commerce_router)
app.include_router(chat_router)

# Mount remote Streamable HTTP MCP endpoint at /mcp (M3).
# Fail visibly at startup if MCP fails to mount — never mask errors silently.
app.mount("/mcp", _mcp_http_app)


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
