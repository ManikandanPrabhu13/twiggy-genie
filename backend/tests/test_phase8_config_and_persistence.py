"""Phase 8 fast unit tests for production config and persistent schema metadata."""

from __future__ import annotations

from pathlib import Path

import pytest

from app.core.config import Settings
from app.models import Base, CheckoutConfirmation


def test_production_requires_database_url():
    with pytest.raises(ValueError, match="DATABASE_URL"):
        Settings(
            APP_ENV="production",
            SECRET_KEY="x" * 40,
            DATABASE_URL="",
        )


def test_production_accepts_valid_secret_and_database_url():
    cfg = Settings(
        APP_ENV="production",
        SECRET_KEY="x" * 40,
        DATABASE_URL="postgresql+asyncpg://user:pass@localhost:5432/twiggy_genie",
    )
    assert cfg.app_env == "production"
    assert cfg.database_url.startswith("postgresql+asyncpg://")


def test_checkout_confirmation_model_and_migration_present():
    assert "checkout_confirmations" in Base.metadata.tables
    table = Base.metadata.tables["checkout_confirmations"]
    assert {
        "confirmation_id",
        "user_id",
        "cart_id",
        "total",
        "fingerprint",
        "expires_at",
        "used",
        "used_at",
        "created_at",
    } <= set(table.columns.keys())
    assert CheckoutConfirmation.__tablename__ == "checkout_confirmations"

    mig_path = (
        Path(__file__).resolve().parents[1]
        / "alembic"
        / "versions"
        / "checkout_confirmations.py"
    )
    text = mig_path.read_text(encoding="utf-8")
    assert 'down_revision = "initial"' in text
    assert 'op.create_table(\n        "checkout_confirmations"' in text
    assert 'op.drop_table("checkout_confirmations")' in text


def test_create_engine_enables_pool_pre_ping_and_recycle():
    from app.core.database import create_engine

    engine = create_engine("postgresql+asyncpg://user:pass@localhost:5432/twiggy_genie")
    try:
        assert engine.sync_engine.pool._pre_ping is True
        assert engine.sync_engine.pool._recycle == 300
    finally:
        engine.sync_engine.dispose()
