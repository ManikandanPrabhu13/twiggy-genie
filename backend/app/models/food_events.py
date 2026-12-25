"""Food event models for Twiggy Genie.

Domain G — Event-based analytics foundation.

* ``food_events`` — append-only event log supporting intra-restaurant
  analytics (top dishes, leaderboards, trending) and inter-restaurant
  analytics (equivalent dish comparisons).

Event types:
    ORDER_PLACED, ORDER_COMPLETED, ORDER_CANCELLED,
    DISH_RATED, DISH_ADDED, DISH_PRICE_CHANGED,
    RESTAURANT_OPENED, BRANCH_ADDED

IMPORTANT:
- Cancelled orders are not counted as completed sales.
- Synthetic demo events must be flagged with ``synthetic = True`` and
  never mixed into real-order aggregations.
- Each event carries an explicit ``source`` for reproducible aggregation.
"""

from __future__ import annotations

from datetime import datetime
from typing import Optional

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Numeric,
    String,
    Text,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class FoodEvent(Base):
    __tablename__ = "food_events"

    id: Mapped[int] = mapped_column(
        autoincrement=True,
        primary_key=True,
    )

    event_type: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
    )

    user_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )

    restaurant_id: Mapped[Optional[str]] = mapped_column(
        ForeignKey("restaurants.id", ondelete="SET NULL"),
        nullable=True,
    )

    dish_id: Mapped[Optional[str]] = mapped_column(
        ForeignKey("dishes.id", ondelete="SET NULL"),
        nullable=True,
    )

    order_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("orders.id", ondelete="SET NULL"),
        nullable=True,
    )

    quantity: Mapped[Optional[int]] = mapped_column(
        nullable=True,
        default=1,
        server_default="1",
    )

    amount: Mapped[Optional[float]] = mapped_column(
        Numeric(12, 2),
        nullable=True,
    )

    synthetic: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
        server_default="false",
    )

    source: Mapped[Optional[str]] = mapped_column(
        String(50),
        nullable=True,
    )

    query_text: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
    )

    occurred_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    __table_args__ = (
        CheckConstraint(
            "event_type IN ('DISH_VIEWED', 'SEARCH_PERFORMED', 'CART_ITEM_ADDED', "
            "'ORDER_PLACED', 'ORDER_COMPLETED', 'ORDER_CANCELLED', "
            "'DISH_RATED', 'DISH_ADDED', "
            "'DISH_PRICE_CHANGED', 'RESTAURANT_OPENED', 'BRANCH_ADDED')",
            name="valid_event_type",
        ),
        CheckConstraint("quantity IS NULL OR quantity >= 0", name="nonnegative_event_quantity"),
        CheckConstraint("amount IS NULL OR amount >= 0", name="nonnegative_event_amount"),
        Index("ix_food_events_type_time", "event_type", "occurred_at"),
        Index("ix_food_events_restaurant_time", "restaurant_id", "occurred_at"),
        Index("ix_food_events_dish_time", "dish_id", "occurred_at"),
        Index("ix_food_events_order", "order_id"),
        Index("ix_food_events_synthetic", "synthetic"),
    )
