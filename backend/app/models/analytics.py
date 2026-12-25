"""Analytics aggregation tables for Twiggy Genie.

Domain G — Precomputed aggregates so leaderboards and analytics stay
fast and reproducible without expensive per-request aggregation.

* ``dish_stats_daily`` — per-restaurant, per-dish, per-day rollups:

  * orders_placed      — number of ORDER_PLACED events
  * orders_completed   — number of ORDER_COMPLETED events
  * orders_cancelled   — number of ORDER_CANCELLED events

IMPORTANT:
- Do not mix popularity (completed order quantity) with satisfaction
  (customer rating) into one score.
- Cancelled orders are never counted as completed sales.
- Keep synthetic demo events out of real-order aggregations
  (flag via ``food_events.synthetic``).
"""

from __future__ import annotations

from datetime import date

from sqlalchemy import (
    CheckConstraint,
    CheckConstraint,
    ForeignKey,
    Index,
    Integer,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class DishStatsDaily(Base):
    __tablename__ = "dish_stats_daily"

    id: Mapped[int] = mapped_column(
        autoincrement=True,
        primary_key=True,
    )

    restaurant_id: Mapped[str] = mapped_column(
        ForeignKey("restaurants.id", ondelete="CASCADE"),
        nullable=False,
    )

    dish_id: Mapped[str] = mapped_column(
        ForeignKey("dishes.id", ondelete="CASCADE"),
        nullable=False,
    )

    event_date: Mapped[date] = mapped_column(
        nullable=False,
    )

    orders_placed: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
        server_default="0",
    )

    orders_completed: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
        server_default="0",
    )

    orders_cancelled: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
        server_default="0",
    )

    ratings_count: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default="0"
    )
    average_rating: Mapped[float | None] = mapped_column(nullable=True)

    __table_args__ = (
        UniqueConstraint(
            "restaurant_id",
            "dish_id",
            "event_date",
            name="uq_dish_stats_daily",
        ),
        Index(
            "ix_dish_stats_date",
            "event_date",
        ),
        CheckConstraint(
            "orders_placed >= 0 AND orders_completed >= 0 AND orders_cancelled >= 0",
            name="nonnegative_order_counts",
        ),
        CheckConstraint("ratings_count >= 0", name="nonnegative_ratings_count"),
        CheckConstraint(
            "average_rating IS NULL OR average_rating BETWEEN 0 AND 5",
            name="valid_average_rating",
        ),
    )
