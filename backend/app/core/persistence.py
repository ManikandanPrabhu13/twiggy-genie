"""PostgreSQL-backed persistence stores for Phase 8 (profiles & checkout confirmations).

Reuses the existing SQLAlchemy models (User, UserFoodProfile, UserAllergy,
Allergen, UserAddress, CheckoutConfirmation) without introducing a second
database abstraction or in-memory production fallback.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone
from typing import Any

from sqlalchemy import delete, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import VALID_DIETS, UserProfile
from app.core.guardrails import DEFAULT_CONFIRMATION_TTL_SECONDS
from app.models.commerce import CheckoutConfirmation
from app.models.food_intelligence import Allergen
from app.models.user import User, UserAddress, UserAllergy, UserFoodProfile


class SQLAlchemyUserProfileStore:
    """Async PostgreSQL-backed store for evaluation users and profiles."""

    def __init__(self, session: AsyncSession):
        self.session = session

    async def _sync_allergens(self, user_id: int, allergens: list[str]) -> list[str]:
        normalized = sorted({str(a).strip().lower() for a in allergens if str(a).strip()})
        await self.session.execute(
            delete(UserAllergy).where(UserAllergy.user_id == user_id)
        )
        for allergen_id in normalized:
            existing = await self.session.scalar(
                select(Allergen).where(Allergen.id == allergen_id)
            )
            if existing is None:
                self.session.add(Allergen(id=allergen_id, name=allergen_id.replace("_", " ").title()))
                await self.session.flush()
            self.session.add(UserAllergy(user_id=user_id, allergen_id=allergen_id))
        await self.session.flush()
        return normalized

    async def _build_profile(self, user_id: int) -> UserProfile | None:
        user = await self.session.scalar(select(User).where(User.id == user_id))
        if user is None:
            return None
        fp = await self.session.scalar(
            select(UserFoodProfile).where(UserFoodProfile.user_id == user_id)
        )
        allergen_rows = (
            await self.session.scalars(
                select(UserAllergy.allergen_id)
                .where(UserAllergy.user_id == user_id)
                .order_by(UserAllergy.allergen_id)
            )
        ).all()
        addr = await self.session.scalar(
            select(UserAddress)
            .where(UserAddress.user_id == user_id)
            .order_by(UserAddress.is_default.desc(), UserAddress.id.asc())
        )
        diet = fp.preferred_diet if fp and fp.preferred_diet else "veg"
        if diet == "egg":
            diet = "eggetarian"
        return UserProfile(
            user_id=user.id,
            diet=diet,
            allergens=list(allergen_rows),
            city=fp.preferred_city if fp and fp.preferred_city else "",
            budget=float(fp.preferred_budget) if fp and fp.preferred_budget is not None else 0.0,
            address=addr.address_line1 if addr else "",
        )

    async def create_user(
        self,
        *,
        diet: str = "veg",
        allergens: list[str] | None = None,
        city: str = "Pune",
        budget: float = 500.0,
        address: str = "",
    ) -> UserProfile:
        norm_diet = diet.strip().lower()
        if norm_diet not in VALID_DIETS:
            raise ValueError(f"Invalid diet '{diet}'. Must be one of {sorted(VALID_DIETS)}.")
        db_diet = "egg" if norm_diet == "eggetarian" else norm_diet
        user = User(
            name="Eval User",
            email=f"eval-{uuid.uuid4().hex}@twiggy-genie.local",
            password_hash="bearer-eval-only",
            is_active=True,
        )
        self.session.add(user)
        await self.session.flush()
        self.session.add(
            UserFoodProfile(
                user_id=user.id,
                preferred_diet=db_diet,
                preferred_city=city.strip(),
                preferred_budget=int(budget),
            )
        )
        if address.strip():
            self.session.add(
                UserAddress(
                    user_id=user.id,
                    label="Default",
                    address_line1=address.strip(),
                    city=city.strip() or "Unknown",
                    postal_code="000000",
                    is_default=True,
                )
            )
        norm_allergens = await self._sync_allergens(user.id, allergens or [])
        await self.session.flush()
        return UserProfile(
            user_id=user.id,
            diet=norm_diet,
            allergens=norm_allergens,
            city=city.strip(),
            budget=float(budget),
            address=address.strip(),
        )

    async def get(self, user_id: int) -> UserProfile | None:
        return await self._build_profile(user_id)

    async def update(self, user_id: int, **fields: Any) -> UserProfile:
        user = await self.session.scalar(select(User).where(User.id == user_id))
        if user is None:
            raise LookupError(f"User profile {user_id} not found.")
        fp = await self.session.scalar(
            select(UserFoodProfile).where(UserFoodProfile.user_id == user_id)
        )
        if fp is None:
            fp = UserFoodProfile(user_id=user_id)
            self.session.add(fp)
            await self.session.flush()
        if "diet" in fields and fields["diet"] is not None:
            norm_diet = str(fields["diet"]).strip().lower()
            if norm_diet not in VALID_DIETS:
                raise ValueError(f"Invalid diet '{norm_diet}'.")
            fp.preferred_diet = "egg" if norm_diet == "eggetarian" else norm_diet
        if "city" in fields and fields["city"] is not None:
            fp.preferred_city = str(fields["city"]).strip()
        if "budget" in fields and fields["budget"] is not None:
            fp.preferred_budget = int(fields["budget"])
        if "allergens" in fields and fields["allergens"] is not None:
            await self._sync_allergens(user_id, list(fields["allergens"]))
        if "address" in fields and fields["address"] is not None:
            addr_text = str(fields["address"]).strip()
            addr = await self.session.scalar(
                select(UserAddress)
                .where(UserAddress.user_id == user_id)
                .order_by(UserAddress.is_default.desc(), UserAddress.id.asc())
            )
            if addr is None and addr_text:
                self.session.add(
                    UserAddress(
                        user_id=user_id,
                        label="Default",
                        address_line1=addr_text,
                        city=fp.preferred_city or "Unknown",
                        postal_code="000000",
                        is_default=True,
                    )
                )
            elif addr is not None:
                addr.address_line1 = addr_text
        await self.session.flush()
        profile = await self._build_profile(user_id)
        assert profile is not None
        return profile


class SQLAlchemyConfirmationStore:
    """Async PostgreSQL-backed single-use confirmation registry.

    Uses ``SELECT ... FOR UPDATE`` and atomic conditional ``UPDATE`` so
    concurrent requests cannot reuse the same confirmation ID.
    """

    def __init__(
        self,
        session: AsyncSession,
        *,
        ttl_seconds: int = DEFAULT_CONFIRMATION_TTL_SECONDS,
    ):
        self.session = session
        self._ttl_seconds = ttl_seconds

    async def issue(
        self,
        *,
        user_id: int,
        cart_id: int,
        total: float,
        fingerprint: str,
        ttl_seconds: int | None = None,
    ) -> CheckoutConfirmation:
        ttl = self._ttl_seconds if ttl_seconds is None else ttl_seconds
        now = datetime.now(timezone.utc)
        rec = CheckoutConfirmation(
            confirmation_id=f"conf_{uuid.uuid4().hex}",
            user_id=user_id,
            cart_id=cart_id,
            total=float(total),
            fingerprint=fingerprint,
            expires_at=now + timedelta(seconds=ttl),
            used=False,
        )
        self.session.add(rec)
        await self.session.flush()
        return rec

    def _check_row(
        self,
        rec: CheckoutConfirmation | None,
        *,
        user_id: int,
        cart_id: int,
        expected_total: float | None = None,
        expected_fingerprint: str | None = None,
    ) -> CheckoutConfirmation:
        if rec is None:
            raise ValueError("Invalid confirmation_id.")
        if rec.used:
            raise ValueError("confirmation_id has already been used.")
        now = datetime.now(timezone.utc)
        expires = rec.expires_at
        if expires.tzinfo is None:
            expires = expires.replace(tzinfo=timezone.utc)
        if expires <= now:
            raise ValueError("confirmation_id has expired. Call preview_order again.")
        if rec.user_id != user_id or rec.cart_id != cart_id:
            raise ValueError("confirmation_id does not match this user or cart.")
        if expected_total is not None and abs(float(rec.total) - float(expected_total)) > 0.01:
            raise ValueError("Cart total changed after preview_order. Preview again.")
        if expected_fingerprint is not None and rec.fingerprint != expected_fingerprint:
            raise ValueError("Cart contents or pricing changed after preview_order. Preview again.")
        return rec

    async def validate(
        self,
        confirmation_id: str,
        *,
        user_id: int,
        cart_id: int,
        expected_total: float | None = None,
        expected_fingerprint: str | None = None,
    ) -> CheckoutConfirmation:
        if not confirmation_id or not isinstance(confirmation_id, str):
            raise ValueError("Missing confirmation_id. Call preview_order first.")
        rec = await self.session.scalar(
            select(CheckoutConfirmation).where(
                CheckoutConfirmation.confirmation_id == confirmation_id
            )
        )
        return self._check_row(
            rec,
            user_id=user_id,
            cart_id=cart_id,
            expected_total=expected_total,
            expected_fingerprint=expected_fingerprint,
        )

    async def consume(
        self,
        confirmation_id: str,
        *,
        user_id: int,
        cart_id: int,
        expected_total: float | None = None,
        expected_fingerprint: str | None = None,
    ) -> CheckoutConfirmation:
        if not confirmation_id or not isinstance(confirmation_id, str):
            raise ValueError("Missing confirmation_id. Call preview_order first.")
        rec = await self.session.scalar(
            select(CheckoutConfirmation)
            .where(CheckoutConfirmation.confirmation_id == confirmation_id)
            .with_for_update()
        )
        self._check_row(
            rec,
            user_id=user_id,
            cart_id=cart_id,
            expected_total=expected_total,
            expected_fingerprint=expected_fingerprint,
        )
        now = datetime.now(timezone.utc)
        result = await self.session.execute(
            update(CheckoutConfirmation)
            .where(
                CheckoutConfirmation.confirmation_id == confirmation_id,
                CheckoutConfirmation.used.is_(False),
                CheckoutConfirmation.user_id == user_id,
                CheckoutConfirmation.cart_id == cart_id,
                CheckoutConfirmation.fingerprint == rec.fingerprint,
                CheckoutConfirmation.expires_at > now,
            )
            .values(used=True, used_at=now)
        )
        if result.rowcount != 1:
            raise ValueError("confirmation_id could not be consumed atomically.")
        await self.session.flush()
        return rec
