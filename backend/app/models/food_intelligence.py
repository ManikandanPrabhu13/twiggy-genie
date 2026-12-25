"""Food intelligence models for Twiggy Genie.

Contains normalized allergen master data, dish categorization,
cross-restaurant dish equivalence groups, and category mappings.
All model classes map to tables in the public schema.

IMPORTANT:
- Two dishes with the same name are not automatically equivalent.
- Equivalence members carry a confidence score (0-1) and an
  ``is_verified`` flag.
- Do not fabricate verified equivalence mappings.
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    Index,
    String,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


# ── Allergen master ──────────────────────────────────────────────

class Allergen(Base):
    __tablename__ = "allergens"

    id: Mapped[str] = mapped_column(
        String(40),
        primary_key=True,
    )

    name: Mapped[str] = mapped_column(
        String(80),
        nullable=False,
        unique=True,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )


class DishAllergen(Base):
    __tablename__ = "dish_allergens"

    dish_id: Mapped[str] = mapped_column(
        String(10),
        ForeignKey("dishes.id", ondelete="CASCADE"),
        primary_key=True,
    )

    allergen_id: Mapped[str] = mapped_column(
        String(40),
        ForeignKey("allergens.id", ondelete="RESTRICT"),
        primary_key=True,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    __table_args__ = (
        Index(
            "ix_dish_allergens_allergen_dish",
            "allergen_id",
            "dish_id",
        ),
    )


class DishCategory(Base):
    __tablename__ = "dish_categories"

    id: Mapped[str] = mapped_column(
        String(50),
        primary_key=True,
    )

    name: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
        unique=True,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )


class DishCategoryMapping(Base):
    __tablename__ = "dish_category_mappings"

    dish_id: Mapped[str] = mapped_column(
        String(10),
        ForeignKey("dishes.id", ondelete="CASCADE"),
        primary_key=True,
    )

    category_id: Mapped[str] = mapped_column(
        String(50),
        ForeignKey("dish_categories.id", ondelete="RESTRICT"),
        primary_key=True,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    __table_args__ = (
        Index(
            "ix_dish_category_category_dish",
            "category_id",
            "dish_id",
        ),
    )


class DishEquivalenceGroup(Base):
    __tablename__ = "dish_equivalence_groups"

    id: Mapped[str] = mapped_column(
        String(50),
        primary_key=True,
    )

    canonical_name: Mapped[str] = mapped_column(
        String(150),
        nullable=False,
        index=True,
    )

    description: Mapped[str] = mapped_column(
        String(500),
        nullable=True,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )


class DishEquivalenceMember(Base):
    __tablename__ = "dish_equivalence_members"

    dish_id: Mapped[str] = mapped_column(
        String(10),
        ForeignKey("dishes.id", ondelete="CASCADE"),
        primary_key=True,
    )

    group_id: Mapped[str] = mapped_column(
        String(50),
        ForeignKey("dish_equivalence_groups.id", ondelete="CASCADE"),
        nullable=False,
    )

    confidence: Mapped[float] = mapped_column(
        Float,
        nullable=False,
    )

    is_verified: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
    )

    __table_args__ = (
        CheckConstraint(
            "confidence BETWEEN 0 AND 1",
            name="valid_equivalence_confidence",
        ),
        Index(
            "ix_equivalence_group_dish",
            "group_id",
            "dish_id",
        ),
    )


class DishRating(Base):
    """User supplied satisfaction score, stored separately from popularity."""

    __tablename__ = "dish_ratings"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    dish_id: Mapped[str] = mapped_column(
        String(10), ForeignKey("dishes.id", ondelete="CASCADE"), nullable=False
    )
    rating: Mapped[float] = mapped_column(Float, nullable=False)
    review: Mapped[str] = mapped_column(String(2000), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    __table_args__ = (
        CheckConstraint("rating BETWEEN 0 AND 5", name="valid_dish_rating"),
        Index("ix_dish_ratings_dish_created", "dish_id", "created_at"),
    )
