"""Food provenance models for Twiggy Genie.

Domain E — Track where food information originated so the platform can
distinguish verified facts from user-provided or synthetic data.

* ``data_sources`` — master list of sources with a source_type.
  Source types: dataset, user, restaurant, verified_external, synthetic.
* ``restaurant_provenance`` — per-restaurant source records.
* ``dish_provenance`` — per-dish source records.

The provenance tables use explicit per-entity foreign keys rather than a
generic polymorphic entity reference so referential integrity is enforced
by the database.
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    Index,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class DataSource(Base):
    __tablename__ = "data_sources"

    id: Mapped[int] = mapped_column(
        autoincrement=True,
        primary_key=True,
    )

    source_type: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
        # dataset, user, restaurant, verified_external, synthetic
    )

    name: Mapped[str] = mapped_column(
        String(200),
        nullable=False,
    )

    description: Mapped[str] = mapped_column(
        Text,
        nullable=True,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    __table_args__ = (
        CheckConstraint(
            "source_type IN ('dataset', 'user', 'restaurant', "
            "'verified_external', 'synthetic')",
            name="valid_source_type",
        ),
        Index("ix_data_sources_type", "source_type"),
        UniqueConstraint("source_type", "name", name="uq_data_sources_type_name"),
    )


class RestaurantProvenance(Base):
    __tablename__ = "restaurant_provenance"

    id: Mapped[int] = mapped_column(
        autoincrement=True,
        primary_key=True,
    )

    restaurant_id: Mapped[str] = mapped_column(
        String(10),
        ForeignKey("restaurants.id", ondelete="CASCADE"),
        nullable=False,
    )

    source_id: Mapped[int] = mapped_column(
        ForeignKey("data_sources.id", ondelete="RESTRICT"),
        nullable=False,
    )

    verification_status: Mapped[str] = mapped_column(
        String(30),
        nullable=True,
        # e.g. verified, unverified, pending
    )

    confidence: Mapped[float] = mapped_column(
        Float,
        nullable=True,
    )

    collected_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )

    last_verified_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    __table_args__ = (
        CheckConstraint(
            "confidence IS NULL OR confidence BETWEEN 0 AND 1",
            name="valid_restaurant_provenance_confidence",
        ),
        Index("ix_restaurant_provenance_restaurant", "restaurant_id"),
        UniqueConstraint("restaurant_id", "source_id", name="uq_restaurant_provenance_source"),
    )


class DishProvenance(Base):
    __tablename__ = "dish_provenance"

    id: Mapped[int] = mapped_column(
        autoincrement=True,
        primary_key=True,
    )

    dish_id: Mapped[str] = mapped_column(
        String(10),
        ForeignKey("dishes.id", ondelete="CASCADE"),
        nullable=False,
    )

    source_id: Mapped[int] = mapped_column(
        ForeignKey("data_sources.id", ondelete="RESTRICT"),
        nullable=False,
    )

    verification_status: Mapped[str] = mapped_column(
        String(30),
        nullable=True,
        # e.g. verified, unverified, pending
    )

    confidence: Mapped[float] = mapped_column(
        Float,
        nullable=True,
    )

    collected_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )

    last_verified_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    __table_args__ = (
        CheckConstraint(
            "confidence IS NULL OR confidence BETWEEN 0 AND 1",
            name="valid_dish_provenance_confidence",
        ),
        Index("ix_dish_provenance_dish", "dish_id"),
        UniqueConstraint("dish_id", "source_id", name="uq_dish_provenance_source"),
    )
