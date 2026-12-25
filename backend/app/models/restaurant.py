
from __future__ import annotations

from datetime import datetime

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    ForeignKey,
    Float,
    Index,
    SmallInteger,
    String,
    Text,
    DateTime,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base


class Restaurant(Base):
    __tablename__ = "restaurants"

    # Primary key: R001, R002, etc.
    id: Mapped[str] = mapped_column(
        String(10),
        primary_key=True
    )

    name: Mapped[str] = mapped_column(
        String(150),
        nullable=False
    )

    city: Mapped[str] = mapped_column(
        String(60),
        nullable=False
    )

    cuisine: Mapped[str] = mapped_column(
        String(80),
        nullable=False
    )

    description: Mapped[str] = mapped_column(
        Text,
        nullable=False
    )

    latitude: Mapped[float] = mapped_column(
        "lat",
        Float,
        nullable=False
    )

    longitude: Mapped[float] = mapped_column(
        "lng",
        Float,
        nullable=False
    )

    rating: Mapped[float] = mapped_column(
        Float,
        nullable=False
    )

    open_hours: Mapped[str] = mapped_column(
        String(30),
        nullable=False
    )

    is_open: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=True
    )

    price_band: Mapped[int] = mapped_column(
        SmallInteger,
        nullable=False
    )

    # Branch / self-referential support: a restaurant may have a parent
    # restaurant for grouping branches. Existing rows are NULL.
    parent_restaurant_id: Mapped[str] = mapped_column(
        String(10),
        ForeignKey("restaurants.id", ondelete="SET NULL"),
        nullable=True,
    )

    branch_code: Mapped[str] = mapped_column(
        String(20),
        nullable=True,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False
    )

    # Commonly used restaurant search indexes
    __table_args__ = (
        Index("ix_restaurants_city_open", "city", "is_open"),
        Index("ix_restaurants_cuisine", "cuisine"),
        CheckConstraint("rating BETWEEN 0 AND 5", name="valid_rating"),
        CheckConstraint("price_band BETWEEN 1 AND 3", name="valid_price_band"),
    )
