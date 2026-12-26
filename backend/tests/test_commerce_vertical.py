import asyncio
from unittest.mock import AsyncMock, MagicMock

import httpx
import pytest
from sqlalchemy.exc import IntegrityError

from app.api.commerce import get_service
from app.main import app
from app.services.commerce import (
    CommerceService,
    Conflict,
    INITIAL_ORDER_STATUS,
    MemoryRepository,
    ORDER_STATUSES,
    ORDER_TRANSITIONS,
    SQLAlchemyRepository,
)


def _make_memory_service() -> tuple[CommerceService, MemoryRepository]:
    repo = MemoryRepository()
    repo.add_test_address(41, 501)
    return CommerceService(repo), repo


async def _create_confirmed_order(
    svc: CommerceService,
    *,
    user_id: int = 41,
    restaurant_id: str = "R001",
    dish_id: str = "D0001",
    key: str = "cart-key-0001",
    address_id: int = 501,
) -> tuple[int, int]:
    cart = await svc.create_cart(user_id, restaurant_id)
    await svc.add(user_id, cart["id"], dish_id, 1)
    order = await svc.confirm(user_id, cart["id"], key, True, address_id)
    return cart["id"], order["id"]


@pytest.mark.asyncio
async def test_cart_to_order_routes_and_idempotency():
    repo = MemoryRepository()
    repo.add_test_address(41, 501)

    async def test_service():
        yield CommerceService(repo)

    app.dependency_overrides[get_service] = test_service
    try:
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as c:
            h = {"X-User-ID": "41"}
            made = await c.post("/api/carts", headers=h, json={"restaurant_id": "R001"})
            assert made.status_code == 200
            cid = made.json()["id"]
            added = await c.post(
                f"/api/carts/{cid}/items",
                headers=h,
                json={"dish_id": "D0001", "quantity": 1},
            )
            assert added.status_code == 200
            cart = await c.get(f"/api/carts/{cid}", headers=h)
            assert cart.status_code == 200 and len(cart.json()["items"]) == 1
            preview = await c.post(f"/api/carts/{cid}/checkout", headers=h)
            assert preview.status_code == 200 and preview.json()["order_created"] is False
            assert repo.order_rows == {}
            badaddr = await c.post(
                f"/api/carts/{cid}/confirm",
                headers=h,
                json={
                    "idempotency_key": "cart-key-0001",
                    "explicit_confirmation": True,
                    "address_id": 999,
                },
            )
            assert badaddr.status_code == 404
            invalid = await c.post(
                f"/api/carts/{cid}/items",
                headers=h,
                json={"dish_id": "D9999", "quantity": 1},
            )
            assert invalid.status_code == 404
            foreign = await c.get(f"/api/carts/{cid}", headers={"X-User-ID": "42"})
            assert foreign.status_code == 403
            order = await c.post(
                f"/api/carts/{cid}/confirm",
                headers=h,
                json={
                    "idempotency_key": "cart-key-0001",
                    "explicit_confirmation": True,
                    "address_id": 501,
                },
            )
            assert order.status_code == 200
            assert order.json()["status"] == INITIAL_ORDER_STATUS == "placed"
            oid = order.json()["id"]
            repeat = await c.post(
                f"/api/carts/{cid}/confirm",
                headers=h,
                json={
                    "idempotency_key": "cart-key-0001",
                    "explicit_confirmation": True,
                    "address_id": 501,
                },
            )
            assert repeat.status_code == 200 and repeat.json()["id"] == oid
            assert len(repo.order_rows) == 1
            detail = await c.get(f"/api/orders/{oid}", headers=h)
            assert detail.status_code == 200
            assert detail.json()["status_history"][0]["status"] == "placed"
    finally:
        app.dependency_overrides.clear()


@pytest.mark.asyncio
async def test_commerce_returns_503_without_database():
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as c:
        response = await c.post(
            "/api/carts", headers={"X-User-ID": "1"}, json={"restaurant_id": "R001"}
        )
        assert response.status_code == 503


@pytest.mark.asyncio
async def test_valid_order_transitions_and_history():
    svc, repo = _make_memory_service()
    assert set(ORDER_TRANSITIONS.keys()) == ORDER_STATUSES
    _, order_id = await _create_confirmed_order(svc)

    for target in ("accepted", "preparing", "out_for_delivery", "delivered"):
        updated = await svc.transition(41, order_id, target, source="kitchen_sim")
        assert updated["status"] == target

    stored = await repo.order(41, order_id)
    assert stored["status"] == "delivered"
    statuses = [entry["status"] for entry in stored["status_history"]]
    assert statuses == ["placed", "accepted", "preparing", "out_for_delivery", "delivered"]
    assert [entry["previous_status"] for entry in stored["status_history"]] == [
        None,
        "placed",
        "accepted",
        "preparing",
        "out_for_delivery",
    ]


@pytest.mark.asyncio
async def test_invalid_order_transitions_rejected():
    svc, repo = _make_memory_service()
    _, order_id = await _create_confirmed_order(svc)

    for bad_target in ("placed", "preparing", "out_for_delivery", "delivered", "unknown"):
        with pytest.raises(Conflict):
            await svc.transition(41, order_id, bad_target)

    # Order status and history remain unchanged after failed transitions.
    stored = await repo.order(41, order_id)
    assert stored["status"] == "placed"
    assert len(stored["status_history"]) == 1


@pytest.mark.asyncio
async def test_cancellation_persistence_via_route_and_terminal_state():
    svc, repo = _make_memory_service()

    async def test_service():
        yield svc

    app.dependency_overrides[get_service] = test_service
    try:
        _, order_id = await _create_confirmed_order(svc)
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as c:
            h = {"X-User-ID": "41"}
            cancelled = await c.post(f"/api/orders/{order_id}/cancel", headers=h)
            assert cancelled.status_code == 200
            assert cancelled.json()["status"] == "cancelled"

            fetched = await c.get(f"/api/orders/{order_id}/tracking", headers=h)
            assert fetched.status_code == 200
            assert fetched.json()["status"] == "cancelled"
            assert [x["status"] for x in fetched.json()["status_history"]] == [
                "placed",
                "cancelled",
            ]

            # Cancelled is terminal.
            again = await c.post(f"/api/orders/{order_id}/cancel", headers=h)
            assert again.status_code == 409
    finally:
        app.dependency_overrides.clear()

    assert len(repo.order_rows[order_id]["status_history"]) == 2


@pytest.mark.asyncio
async def test_idempotency_key_cannot_be_reused_for_another_cart():
    svc, _ = _make_memory_service()
    cart_a, order_a = await _create_confirmed_order(svc, key="shared-key-0001")

    cart_b = await svc.create_cart(41, "R001")
    await svc.add(41, cart_b["id"], "D0001", 1)
    assert cart_a != cart_b["id"]

    with pytest.raises(Conflict, match="another cart"):
        await svc.confirm(41, cart_b["id"], "shared-key-0001", True, 501)

    # Original order remains untouched.
    assert (await svc.repo.order(41, order_a))["cart_id"] == cart_a


@pytest.mark.asyncio
async def test_concurrent_confirmation_creates_single_order():
    svc, repo = _make_memory_service()
    cart = await svc.create_cart(41, "R001")
    await svc.add(41, cart["id"], "D0001", 1)

    results = await asyncio.gather(
        svc.confirm(41, cart["id"], "concurrent-key-1", True, 501),
        svc.confirm(41, cart["id"], "concurrent-key-1", True, 501),
        svc.confirm(41, cart["id"], "concurrent-key-1", True, 501),
    )

    assert len({r["id"] for r in results}) == 1
    assert len(repo.order_rows) == 1


@pytest.mark.asyncio
async def test_concurrent_confirmation_different_keys_same_cart():
    svc, repo = _make_memory_service()
    cart = await svc.create_cart(41, "R001")
    await svc.add(41, cart["id"], "D0001", 1)

    outcomes = await asyncio.gather(
        svc.confirm(41, cart["id"], "diff-key-0001", True, 501),
        svc.confirm(41, cart["id"], "diff-key-0002", True, 501),
        return_exceptions=True,
    )

    successes = [o for o in outcomes if isinstance(o, dict)]
    conflicts = [o for o in outcomes if isinstance(o, Conflict)]
    assert len(successes) == 1
    assert len(conflicts) == 1
    assert len(repo.order_rows) == 1


@pytest.mark.asyncio
async def test_sqlalchemy_repository_idempotency_integrity_error_replay():
    """Unit-test IntegrityError replay handling without claiming live Postgres verification."""
    session = AsyncMock()
    session.add = MagicMock()

    cart_row = MagicMock(id=7, user_id=41, restaurant_id="R001", status="OPEN")
    address_row = MagicMock(id=501, user_id=41)
    existing_order = MagicMock(id=99, cart_id=7, user_id=41)

    # 1) Initial idempotency lookup returns None
    # 2) _cart lookup returns OPEN cart row (FOR UPDATE)
    # 3) Post-lock idempotency re-check returns None
    # 4) address lookup returns user address
    # 5) After IntegrityError, replay lookup returns existing_order
    session.scalar = AsyncMock(side_effect=[None, cart_row, None, address_row, existing_order])

    class _NestedTx:
        async def __aenter__(self):
            return self

        async def __aexit__(self, exc_type, exc, tb):
            return False

    session.begin_nested = MagicMock(return_value=_NestedTx())
    session.flush = AsyncMock(side_effect=IntegrityError("INSERT", {}, Exception("dup")))

    repo = SQLAlchemyRepository(session)
    replayed_payload = {
        "id": 99,
        "cart_id": 7,
        "user_id": 41,
        "status": "placed",
        "subtotal": 100.0,
        "total": 100.0,
        "simulated": True,
        "items": [],
        "status_history": [],
    }
    repo.order = AsyncMock(return_value=replayed_payload)

    result = await repo.confirm(
        {"id": 7, "user_id": 41, "restaurant_id": "R001", "status": "OPEN"},
        41,
        "dup-key-0001",
        {"items": [], "subtotal": 100.0, "total": 100.0},
        501,
    )
    assert result == replayed_payload
    repo.order.assert_awaited_once_with(41, 99)


@pytest.mark.asyncio
async def test_sqlalchemy_repository_status_transition_persists_history():
    """Unit-test SQLAlchemy transition persistence & rollback boundary (mocked session)."""
    session = AsyncMock()
    added_objects = []
    session.add = MagicMock(side_effect=added_objects.append)

    order_row = MagicMock(id=12, user_id=41, cart_id=7, status="PLACED")
    session.scalar = AsyncMock(return_value=order_row)

    class _NestedTx:
        async def __aenter__(self):
            return self

        async def __aexit__(self, exc_type, exc, tb):
            return False

    session.begin_nested = MagicMock(return_value=_NestedTx())
    repo = SQLAlchemyRepository(session)
    repo.order = AsyncMock(return_value={"id": 12, "status": "cancelled"})

    result = await repo.update_order_status(41, 12, "cancelled", source="user_cancel")
    assert result["status"] == "cancelled"
    assert order_row.status == "CANCELLED"
    assert len(added_objects) == 1
    assert added_objects[0].previous_status == "PLACED"
    assert added_objects[0].new_status == "CANCELLED"
    assert added_objects[0].source == "user_cancel"
    session.flush.assert_awaited_once()
