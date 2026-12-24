
from __future__ import annotations

from decimal import Decimal

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Float,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    SmallInteger,
    String,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class Dish(Base):
    __tablename__ = "dishes"

    # Original dataset ID: D0001, D0002, etc.
    id: Mapped[str] = mapped_column(
        String(10),
        primary_key=True
    )

    # Connects each dish to its restaurant
    restaurant_id: Mapped[str] = mapped_column(
        String(10),
        ForeignKey("restaurants.id", ondelete="RESTRICT"),
        nullable=False
    )

    name: Mapped[str] = mapped_column(
        String(150),
        nullable=False
    )

    # veg, egg or nonveg
    veg_type: Mapped[str] = mapped_column(
        String(20),
        nullable=False
    )

    jain_friendly: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False
    )

    # Dataset supports spice levels from 0 to 5
    spice_level: Mapped[int] = mapped_column(
        SmallInteger,
        nullable=False
    )

    # Store Indian rupee prices accurately
    price: Mapped[Decimal] = mapped_column(
        Numeric(10, 2),
        nullable=False
    )

    prep_minutes: Mapped[int] = mapped_column(
        Integer,
        nullable=False
    )

    rating: Mapped[float] = mapped_column(
        Float,
        nullable=False
    )

    __table_args__ = (
        CheckConstraint(
            "veg_type IN ('veg', 'egg', 'nonveg')",
            name="valid_veg_type"
        ),
        CheckConstraint(
            "spice_level BETWEEN 0 AND 5",
            name="valid_spice_level"
        ),
        CheckConstraint(
            "price > 0",
            name="positive_price"
        ),
        CheckConstraint(
            "prep_minutes >= 0",
            name="valid_prep_time"
        ),
        CheckConstraint(
            "rating BETWEEN 0 AND 5",
            name="valid_rating"
        ),

        # Common dish search patterns
        Index(
            "ix_dishes_restaurant_veg",
            "restaurant_id",
            "veg_type"
        ),
        Index(
            "ix_dishes_price",
            "price"
        ),
    )
