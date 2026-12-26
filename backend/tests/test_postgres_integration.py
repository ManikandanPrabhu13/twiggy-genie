"""Real PostgreSQL integration tests for SQLAlchemyRepository and CommerceService.

These tests ONLY run against a real, explicitly configured PostgreSQL database:
- Set ``POSTGRES_TEST_URL`` to a ``postgresql+asyncpg://...`` development/test URL.
- Never silently substitutes SQLite.
- Creates isolated per-test synthetic user/address rows and deletes them on teardown
  so catalogue rows (R001/D0001) are never altered or removed.
"""

from __future__ import annotations

import asyncio
import os
import uuid

import pytest
import pytest_asyncio
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.models.commerce import Cart, Order, OrderStatusHistory
from app.models.dish import Dish
from app.models.restaurant import Restaurant
from app.models.user import User, UserAddress
from app.services.commerce import (
    CommerceService,
    Conflict,
    SQLAlchemyRepository,
)

POSTGRES_TEST_URL = os.environ.get("POSTGRES_TEST_URL", "").strip()

pytestmark = [
    pytest.mark.asyncio,
    pytest.mark.skipif(
        not POSTGRES_TEST_URL,
        reason=(
            "PostgreSQL integration tests skipped: POSTGRES_TEST_URL is not configured. "
            "No SQLite substitution is performed."
        ),
    ),
]


def _ensure_postgres_url(url: str) -> None:
    if not url.startswith(("postgresql+asyncpg://", "postgresql://")):
        raise pytest.fail(
            "POSTGRES_TEST_URL must use a PostgreSQL DSN (postgresql+asyncpg://...)."
        )


@pytest_asyncio.fixture
async def pg_session_factory():
    _ensure_postgres_url(POSTGRES_TEST_URL)
    engine = create_async_engine(POSTGRES_TEST_URL, future=True)
    factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    try:
        async with factory() as session:
            # Verify seeded catalogue prerequisites without modifying them.
            restaurant = await session.scalar(select(Restaurant).where(Restaurant.id == "R001"))
            dish = await session.scalar(select(Dish).where(Dish.id == "D0001"))
            if restaurant is None or dish is None:
                pytest.skip("Catalogue rows R001/D0001 not seeded in POSTGRES_TEST_URL.")
        yield factory
    finally:
        await engine.dispose()


@pytest_asyncio.fixture
async def pg_user_and_address(pg_session_factory):
    """Create an isolated user + address and remove all dependent rows on teardown."""
    email = f"pgtest-{uuid.uuid4().hex}@example.invalid"
    async with pg_session_factory() as session:
        user = User(name="PG Integration Test", email=email, password_hash="not-a-real-hash")
        session.add(user)
        await session.flush()
        address = UserAddress(
            user_id=user.id,
            label="Test",
            address_line1="1 Test Street",
            city="Pune",
            postal_code="411001",
            is_default=True,
        )
        session.add(address)
        await session.commit()
        user_id, address_id = user.id, address.id

    try:
        yield user_id, address_id
    finally:
        async with pg_session_factory() as session:
            # Delete orders first because orders.cart_id and orders.address_id use RESTRICT.
            await session.execute(delete(Order).where(Order.user_id == user_id))
            await session.execute(delete(Cart).where(Cart.user_id == user_id))
            await session.execute(delete(UserAddress).where(UserAddress.user_id == user_id))
            await session.execute(delete(User).where(User.id == user_id))
            await session.commit()


async def test_postgres_cart_to_order_and_idempotency_lifecycle(
    pg_session_factory, pg_user_and_address
):
    """Covers scenarios 1-8, 10, 11 against live PostgreSQL."""
    user_id, address_id = pg_user_and_address
    key = f"pg-idem-{uuid.uuid4().hex[:12]}"

    async with pg_session_factory() as session:
        svc = CommerceService(SQLAlchemyRepository(session))

        # 1. Create cart
        cart = await svc.create_cart(user_id, "R001")
        cart_id = cart["id"]

        # 2. Add catalogue dish
        updated = await svc.add(user_id, cart_id, "D0001", 2)
        assert len(updated["items"]) == 1
        assert updated["items"][0]["quantity"] == 2

        # 3. Retrieve cart
        fetched_cart = await svc.cart(user_id, cart_id)
        assert fetched_cart["id"] == cart_id
        assert fetched_cart["subtotal"] > 0

        # 4. Checkout preview (must not create order)
        preview = await svc.checkout(user_id, cart_id)
        assert preview["order_created"] is False
        assert preview["requires_explicit_confirmation"] is True

        # 5. Explicit order confirmation
        order = await svc.confirm(user_id, cart_id, key, True, address_id)
        order_id = order["id"]
        assert order["status"] == "placed"
        await session.commit()

    # 6. Retrieve order in a fresh session
    async with pg_session_factory() as session:
        svc = CommerceService(SQLAlchemyRepository(session))
        fetched = await svc.repo.order(user_id, order_id)
        assert fetched["id"] == order_id
        assert fetched["status"] == "placed"

        # 7. Repeat confirmation with same idempotency key returns original order
        replayed = await svc.confirm(user_id, cart_id, key, True, address_id)
        assert replayed["id"] == order_id

        # 8. Reject key reuse with another cart
        other_cart = await svc.create_cart(user_id, "R001")
        await svc.add(user_id, other_cart["id"], "D0001", 1)
        with pytest.raises(Conflict, match="another cart"):
            await svc.confirm(user_id, other_cart["id"], key, True, address_id)

        # 10. Cancel order
        cancelled = await svc.transition(user_id, order_id, "cancelled", source="pg_test")
        assert cancelled["status"] == "cancelled"
        await session.commit()

    # 11. Verify persisted status history in a fresh session
    async with pg_session_factory() as session:
        history_rows = (
            await session.scalars(
                select(OrderStatusHistory)
                .where(OrderStatusHistory.order_id == order_id)
                .order_by(OrderStatusHistory.id)
            )
        ).all()
        assert [row.new_status for row in history_rows] == ["PLACED", "CANCELLED"]
        assert history_rows[1].previous_status == "PLACED"
        assert history_rows[1].source == "pg_test"


async def test_postgres_concurrent_confirmation_same_key(
    pg_session_factory, pg_user_and_address
):
    """Covers scenario 9 across independent PostgreSQL sessions."""
    user_id, address_id = pg_user_and_address
    key = f"pg-race-{uuid.uuid4().hex[:12]}"

    async with pg_session_factory() as session:
        svc = CommerceService(SQLAlchemyRepository(session))
        cart = await svc.create_cart(user_id, "R001")
        await svc.add(user_id, cart["id"], "D0001", 1)
        await session.commit()
        cart_id = cart["id"]

    async def confirm_once():
        async with pg_session_factory() as session:
            svc = CommerceService(SQLAlchemyRepository(session))
            result = await svc.confirm(user_id, cart_id, key, True, address_id)
            await session.commit()
            return result

    results = await asyncio.gather(confirm_once(), confirm_once(), confirm_once())
    assert len({r["id"] for r in results}) == 1

    async with pg_session_factory() as session:
        orders = (
            await session.scalars(select(Order).where(Order.user_id == user_id))
        ).all()
        assert len(orders) == 1


async def test_postgres_rollback_on_invalid_transition_and_failure(
    pg_session_factory, pg_user_and_address
):
    """Covers scenario 12 against live PostgreSQL."""
    user_id, address_id = pg_user_and_address
    key = f"pg-rb-{uuid.uuid4().hex[:12]}"

    async with pg_session_factory() as session:
        svc = CommerceService(SQLAlchemyRepository(session))
        cart = await svc.create_cart(user_id, "R001")
        await svc.add(user_id, cart["id"], "D0001", 1)
        order = await svc.confirm(user_id, cart["id"], key, True, address_id)
        await session.commit()
        order_id = order["id"]

    # Invalid transition must fail and persist nothing.
    async with pg_session_factory() as session:
        svc = CommerceService(SQLAlchemyRepository(session))
        with pytest.raises(Conflict):
            await svc.transition(user_id, order_id, "delivered", source="pg_test")
        await session.rollback()

    # Valid transition followed by explicit rollback must not persist.
    async with pg_session_factory() as session:
        svc = CommerceService(SQLAlchemyRepository(session))
        await svc.transition(user_id, order_id, "cancelled", source="pg_test_rollback")
        await session.rollback()

    async with pg_session_factory() as session:
        refreshed = await session.scalar(select(Order).where(Order.id == order_id))
        assert refreshed is not None and refreshed.status == "PLACED"
        history_rows = (
            await session.scalars(
                select(OrderStatusHistory).where(OrderStatusHistory.order_id == order_id)
            )
        ).all()
        assert len(history_rows) == 1
        assert history_rows[0].new_status == "PLACED"


async def test_postgres_user_profile_persistence_and_isolation(pg_session_factory):
    """Verify persistent user creation, profile update, unknown-user rejection, and isolation."""
    from app.core.persistence import SQLAlchemyUserProfileStore

    created_ids: list[int] = []
    try:
        async with pg_session_factory() as session:
            store = SQLAlchemyUserProfileStore(session)
            user_a = await store.create_user(
                diet="jain", allergens=["peanut"], city="Pune", budget=400, address="10 A Lane"
            )
            user_b = await store.create_user(
                diet="nonveg", allergens=[], city="Mumbai", budget=800, address="20 B Road"
            )
            created_ids.extend([user_a.user_id, user_b.user_id])
            await session.commit()

        # Verify persistence across a fresh session
        async with pg_session_factory() as session:
            store = SQLAlchemyUserProfileStore(session)
            loaded_a = await store.get(user_a.user_id)
            loaded_b = await store.get(user_b.user_id)
            assert loaded_a is not None and loaded_a.diet == "jain"
            assert loaded_a.allergens == ["peanut"]
            assert loaded_b is not None and loaded_b.city == "Mumbai"

            # Update user A without affecting user B
            await store.update(user_a.user_id, budget=650, allergens=["dairy"])
            await session.commit()

            # Unknown user raises LookupError and does not create a profile
            with pytest.raises(LookupError):
                await store.update(99999999, budget=100)
            assert await store.get(99999999) is None

        async with pg_session_factory() as session:
            store = SQLAlchemyUserProfileStore(session)
            reloaded_a = await store.get(user_a.user_id)
            reloaded_b = await store.get(user_b.user_id)
            assert reloaded_a is not None and reloaded_a.budget == 650.0
            assert reloaded_a.allergens == ["dairy"]
            assert reloaded_b is not None and reloaded_b.budget == 800.0
    finally:
        if created_ids:
            async with pg_session_factory() as session:
                await session.execute(delete(User).where(User.id.in_(created_ids)))
                await session.commit()


async def test_postgres_confirmation_persistence_expiry_fingerprint_and_concurrency(
    pg_session_factory, pg_user_and_address
):
    """Verify persistent single-use confirmation IDs under concurrency on live PostgreSQL."""
    from app.core.persistence import SQLAlchemyConfirmationStore

    user_id, _ = pg_user_and_address

    async with pg_session_factory() as session:
        cart = Cart(user_id=user_id, restaurant_id="R001", status="OPEN")
        session.add(cart)
        await session.flush()
        cart_id = cart.id
        store = SQLAlchemyConfirmationStore(session)
        expired = await store.issue(
            user_id=user_id, cart_id=cart_id, total=200.0, fingerprint="fp-1", ttl_seconds=-5
        )
        active = await store.issue(
            user_id=user_id, cart_id=cart_id, total=200.0, fingerprint="fp-good", ttl_seconds=300
        )
        await session.commit()
        expired_id, active_id = expired.confirmation_id, active.confirmation_id

    # Expired and mismatched fingerprint rejected in a fresh session
    async with pg_session_factory() as session:
        store = SQLAlchemyConfirmationStore(session)
        with pytest.raises(ValueError, match="expired"):
            await store.validate(
                expired_id, user_id=user_id, cart_id=cart_id, expected_total=200.0, expected_fingerprint="fp-1"
            )
        with pytest.raises(ValueError, match="contents or pricing changed"):
            await store.validate(
                active_id, user_id=user_id, cart_id=cart_id, expected_total=200.0, expected_fingerprint="fp-other"
            )

    # Concurrent consumption: exactly one succeeds
    async def try_consume():
        async with pg_session_factory() as session:
            store = SQLAlchemyConfirmationStore(session)
            try:
                await store.consume(
                    active_id, user_id=user_id, cart_id=cart_id, expected_total=200.0, expected_fingerprint="fp-good"
                )
                await session.commit()
                return "ok"
            except ValueError:
                await session.rollback()
                return "rejected"

    outcomes = await asyncio.gather(try_consume(), try_consume(), try_consume())
    assert outcomes.count("ok") == 1
    assert outcomes.count("rejected") == 2
