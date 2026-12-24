
from __future__ import annotations

from sqlalchemy import (
    ForeignKey,
    Index,
    String,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class Allergen(Base):
    __tablename__ = "allergens"

    # Stable machine-readable identifier:
    # peanut, dairy, gluten, soy, etc.
    id: Mapped[str] = mapped_column(
        String(40),
        primary_key=True
    )

    name: Mapped[str] = mapped_column(
        String(80),
        nullable=False,
        unique=True
    )


class DishAllergen(Base):
    __tablename__ = "dish_allergens"

    # A dish can have multiple allergens.
    dish_id: Mapped[str] = mapped_column(
        String(10),
        ForeignKey("dishes.id", ondelete="CASCADE"),
        primary_key=True
    )

    # An allergen can belong to multiple dishes.
    allergen_id: Mapped[str] = mapped_column(
        String(40),
        ForeignKey("allergens.id", ondelete="RESTRICT"),
        primary_key=True
    )

    __table_args__ = (
        Index(
            "ix_dish_allergens_allergen_dish",
            "allergen_id",
            "dish_id"
        ),
    )


class DishCategory(Base):
    __tablename__ = "dish_categories"

    id: Mapped[str] = mapped_column(
        String(50),
        primary_key=True
    )

    name: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
        unique=True
    )


class DishCategoryMapping(Base):
    __tablename__ = "dish_category_mappings"

    dish_id: Mapped[str] = mapped_column(
        String(10),
        ForeignKey("dishes.id", ondelete="CASCADE"),
        primary_key=True
    )

    category_id: Mapped[str] = mapped_column(
        String(50),
        ForeignKey("dish_categories.id", ondelete="RESTRICT"),
        primary_key=True
    )

    __table_args__ = (
        Index(
            "ix_dish_category_category_dish",
            "category_id",
            "dish_id"
        ),
    )

class DishEquivalenceGroup(Base):
    __tablename__ = "dish_equivalence_groups"

    id: Mapped[str] = mapped_column(
        String(50),
        primary_key=True
    )

    canonical_name: Mapped[str] = mapped_column(
        String(150),
        nullable=False,
        index=True
    )

    description: Mapped[str] = mapped_column(
        String(500),
        nullable=True
    )

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Float,
    ForeignKey,
    Index,
    String,
)


class DishEquivalenceMember(Base):
    __tablename__ = "dish_equivalence_members"

    dish_id: Mapped[str] = mapped_column(
        String(10),
        ForeignKey("dishes.id", ondelete="CASCADE"),
        primary_key=True
    )

    group_id: Mapped[str] = mapped_column(
        String(50),
        ForeignKey("dish_equivalence_groups.id", ondelete="CASCADE"),
        nullable=False
    )

    confidence: Mapped[float] = mapped_column(
        Float,
        nullable=False
    )

    is_verified: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False
    )

    __table_args__ = (
        CheckConstraint(
            "confidence BETWEEN 0 AND 1",
            name="valid_equivalence_confidence"
        ),
        Index(
            "ix_equivalence_group_dish",
            "group_id",
            "dish_id"
        ),
    )
