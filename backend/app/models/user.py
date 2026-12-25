"""User identity, authentication, and personal food intelligence models.

Domain A — User identity and authentication:

* ``users`` — registered users, credentials never stored in plaintext.
* ``user_access_tokens`` — hashed tokens with expiry/revocation.
* ``user_addresses`` — saved delivery addresses; never overwritten by
  untrusted restaurant data.

Domain B — Personal food intelligence (distinct from preferences):

* ``user_food_profiles`` — diet, spice tolerance, budget, city.
* ``user_allergies`` — allergy links to normalized allergens with severity.
* ``user_dietary_restrictions`` — dietary rules (e.g. halal, kosher).
* ``user_food_preferences`` — preference type/value pairs.
* ``user_avoided_ingredients`` — avoided ingredients with a reason.
* ``recommendation_feedback`` — user feedback on recommended dishes.

IMPORTANT:
- Allergies are not equivalent to preferences or disliked ingredients.
- A disliked ingredient is not automatically an allergy.
- Jain, vegetarian, egg and non-vegetarian rules are represented
  correctly via ``user_food_profiles.preferred_diet``.
- The dataset does not provide ingredient-level safety information;
  do not silently infer missing allergy information.
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


# ── Domain A: User identity and authentication ───────────────────

class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(
        autoincrement=True,
        primary_key=True,
    )

    name: Mapped[str] = mapped_column(
        String(150),
        nullable=False,
    )

    email: Mapped[str] = mapped_column(
        String(254),
        nullable=False,
        unique=True,
        index=True,
    )

    password_hash: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
    )

    is_active: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=True,
        server_default="true",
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


class UserAccessToken(Base):
    __tablename__ = "user_access_tokens"

    id: Mapped[int] = mapped_column(
        autoincrement=True,
        primary_key=True,
    )

    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )

    token_hash: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
        index=True,
    )

    name: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
    )

    expires_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )

    last_used_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    revoked_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    __table_args__ = (
        Index("ix_user_access_tokens_user", "user_id"),
    )


class UserAddress(Base):
    __tablename__ = "user_addresses"

    id: Mapped[int] = mapped_column(
        autoincrement=True,
        primary_key=True,
    )

    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )

    label: Mapped[str] = mapped_column(
        String(80),
        nullable=False,
    )

    address_line1: Mapped[str] = mapped_column(
        String,
        nullable=False,
    )

    address_line2: Mapped[str] = mapped_column(
        String,
        nullable=True,
    )

    city: Mapped[str] = mapped_column(
        String(60),
        nullable=False,
    )

    postal_code: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
    )

    is_default: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
        server_default="false",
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

    __table_args__ = (
        Index("ix_user_addresses_user", "user_id"),
    )


# ── Domain B: Personal food intelligence ─────────────────────────

class UserFoodProfile(Base):
    __tablename__ = "user_food_profiles"

    id: Mapped[int] = mapped_column(
        autoincrement=True,
        primary_key=True,
    )

    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
        index=True,
    )

    preferred_diet: Mapped[str] = mapped_column(
        String(30),
        nullable=True,
        # e.g. veg, nonveg, jain
    )

    cuisine_preferences: Mapped[str] = mapped_column(
        String(500),
        nullable=True,
    )

    spice_tolerance: Mapped[int] = mapped_column(
        nullable=True,
        # Dataset scale is 0-5.
    )

    preferred_budget: Mapped[int] = mapped_column(
        nullable=True,
        # preferred order budget in rupees
    )

    preferred_city: Mapped[str] = mapped_column(
        String(60),
        nullable=True,
    )

    __table_args__ = (
        CheckConstraint(
            "preferred_diet IS NULL OR preferred_diet IN ('veg', 'egg', 'nonveg', 'jain')",
            name="valid_preferred_diet",
        ),
        CheckConstraint(
            "spice_tolerance IS NULL OR spice_tolerance BETWEEN 0 AND 5",
            name="valid_spice_tolerance",
        ),
        CheckConstraint(
            "preferred_budget IS NULL OR preferred_budget >= 0",
            name="nonnegative_preferred_budget",
        ),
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


class UserAllergy(Base):
    __tablename__ = "user_allergies"

    id: Mapped[int] = mapped_column(
        autoincrement=True,
        primary_key=True,
    )

    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    allergen_id: Mapped[str] = mapped_column(
        String(40),
        ForeignKey("allergens.id", ondelete="RESTRICT"),
        nullable=False,
    )

    severity: Mapped[str] = mapped_column(
        String(50),
        nullable=True,
        # e.g. mild, moderate, severe, life_threatening
    )

    notes: Mapped[str] = mapped_column(
        Text,
        nullable=True,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    __table_args__ = (
        UniqueConstraint("user_id", "allergen_id", name="uq_user_allergy"),
        Index("ix_user_allergies_user_allergen", "user_id", "allergen_id"),
    )


class UserDietaryRestriction(Base):
    __tablename__ = "user_dietary_restrictions"

    id: Mapped[int] = mapped_column(
        autoincrement=True,
        primary_key=True,
    )

    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    restriction_type: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        # e.g. halal, kosher, no_pork, no_beef
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )


class UserFoodPreference(Base):
    __tablename__ = "user_food_preferences"

    id: Mapped[int] = mapped_column(
        autoincrement=True,
        primary_key=True,
    )

    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    preference_type: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        # e.g. favorite_cuisine, disliked_ingredient
    )

    value: Mapped[str] = mapped_column(
        String(255),
        nullable=True,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )


class UserAvoidedIngredient(Base):
    __tablename__ = "user_avoided_ingredients"

    id: Mapped[int] = mapped_column(
        autoincrement=True,
        primary_key=True,
    )

    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    ingredient: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
    )

    reason: Mapped[str] = mapped_column(
        Text,
        nullable=True,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )


class RecommendationFeedback(Base):
    __tablename__ = "recommendation_feedback"

    id: Mapped[int] = mapped_column(
        autoincrement=True,
        primary_key=True,
    )

    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    dish_id: Mapped[str] = mapped_column(
        String(10),
        ForeignKey("dishes.id", ondelete="CASCADE"),
        nullable=False,
    )

    feedback_type: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        # e.g. liked, disliked, neutral
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
