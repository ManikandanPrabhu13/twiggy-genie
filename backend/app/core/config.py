"""Application settings for Twiggy Genie.

All configuration is loaded from environment variables via pydantic-settings.
Place real values in a local ``.env`` (git-ignored) for development, or inject
them through your platform (Neon, Render) in production. Never commit secrets.
"""

from __future__ import annotations

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings

_INSECURE_SECRET_DEFAULTS = frozenset({
    "",
    "change-me",
    "change-me-to-a-strong-secret",
    "secret",
})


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
    gemini_model: str = Field("gemini-3.5-flash-lite", alias="GEMINI_MODEL")

    # CORS
    cors_origins: str = Field("http://localhost:3000", alias="CORS_ORIGINS")

    # MCP
    mcp_server_url: str = Field("http://localhost:8000", alias="MCP_SERVER_URL")
    mcp_issuer_url: str = Field("http://localhost:8000", alias="MCP_ISSUER_URL")
    mcp_resource_server_url: str = Field("http://localhost:8000/mcp", alias="MCP_RESOURCE_SERVER_URL")

    model_config = {
        "env_file": ".env",
        "env_file_encoding": "utf-8",
        "extra": "ignore",
    }

    @model_validator(mode="after")
    def _validate_production_config(self) -> "Settings":
        if self.app_env.strip().lower() == "production":
            if self.secret_key.strip() in _INSECURE_SECRET_DEFAULTS or len(self.secret_key.strip()) < 32:
                raise ValueError(
                    "In production (APP_ENV=production), SECRET_KEY must be set to a "
                    "non-default value of at least 32 characters."
                )
            if not self.database_url.strip():
                raise ValueError(
                    "In production (APP_ENV=production), DATABASE_URL must be configured."
                )
        return self


settings = Settings()
