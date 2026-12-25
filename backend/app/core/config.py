"""Application settings for Twiggy Genie.

All configuration is loaded from environment variables via pydantic-settings.
Place real values in a local ``.env`` (git-ignored) for development, or inject
them through your platform (Neon, Render) in production. Never commit secrets.
"""

from __future__ import annotations

from pydantic import Field
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """Runtime configuration."""

    # Application
    app_env: str = Field("development", alias="APP_ENV")
    app_name: str = Field("Twiggy Genie API", alias="APP_NAME")
    app_debug: bool = Field(True, alias="APP_DEBUG")

    # Security
    secret_key: str = Field("change-me-to-a-strong-secret", alias="SECRET_KEY")
    token_expiry_seconds: int = Field(3600, alias="TOKEN_EXPIRY_SECONDS")
    refresh_token_expiry_seconds: int = Field(604800, alias="REFRESH_TOKEN_EXPIRY_SECONDS")

    # Database (Neon PostgreSQL via asyncpg). Defaults to empty string so
    # database-independent catalogue/intelligence routes can start locally.
    database_url: str = Field("", alias="DATABASE_URL")

    # Gemini API
    gemini_api_key: str = Field("", alias="GEMINI_API_KEY")
    gemini_model: str = Field("gemini-2.0-flash", alias="GEMINI_MODEL")

    # CORS
    cors_origins: str = Field("http://localhost:3000", alias="CORS_ORIGINS")

    # MCP
    mcp_server_url: str = Field("http://localhost:8000", alias="MCP_SERVER_URL")

    model_config = {
        "env_file": ".env",
        "env_file_encoding": "utf-8",
        "extra": "ignore",
    }


settings = Settings()
