from __future__ import annotations

import asyncio
from datetime import datetime, timezone
from decimal import Decimal
from typing import Protocol

from app.services import catalogue


# Canonical order status vocabulary matching the database CHECK constraint in
# app/models/commerce.py (stored uppercase in DB, returned lowercase in API).
ORDER_STATUSES: frozenset[str] = frozenset({
    "placed",
    "accepted",
    "preparing",
    "out_for_delivery",
    "delivered",
    "cancelled",
})

ORDER_TRANSITIONS: dict[str, frozenset[str]] = {
    "placed": frozenset({"accepted", "cancelled"}),
    "accepted": frozenset({"preparing", "cancelled"}),
    "preparing": frozenset({"out_for_delivery", "cancelled"}),
    "out_for_delivery": frozenset({"delivered"}),
    "delivered": frozenset(),
    "cancelled": frozenset(),
}

INITIAL_ORDER_STATUS = "placed"


class CommerceError(Exception):
    status_code = 400


class NotFound(CommerceError):
    status_code = 404


class Forbidden(CommerceError):
    status_code = 403


class Conflict(CommerceError):
    status_code = 409


def validate_order_transition(current_status: str, new_status: str) -> tuple[str, str]:
    """Validate and normalize a status transition against the canonical contract."""
    current = current_status.strip().lower()
    target = new_status.strip().lower()
    if target not in ORDER_STATUSES:
        raise Conflict(f"Unknown order status: {target}")
    if target not in ORDER_TRANSITIONS.get(current, frozenset()):
        raise Conflict(f"Invalid order status transition: {current} -> {target}")
    return current, target


class Repository(Protocol):
    test_only: bool

    async def create_cart(self, user_id: int, restaurant_id: str) -> dict: ...
    async def get_cart(self, user_id: int, cart_id: int) -> dict: ...
    async def save_cart(self, cart: dict) -> None: ...
    async def order(self, user_id: int, order_id: int) -> dict: ...
    async def orders(self, user_id: int) -> list[dict]: ...
    async def confirm(
        self,
        cart: dict,
        user_id: int,
        key: str,
        preview: dict,
        address_id: int | None = None,
    ) -> dict: ...
    async def find_confirmation(self, user_id: int, key: str) -> dict | None: ...
    async def update_order_status(
        self,
        user_id: int,
        order_id: int,
        new_status: str,
        *,
        source: str = "api",
    ) -> dict: ...


class MemoryRepository:
    """Explicitly test-only repository; the API never selects this class."""

    test_only = True

    def __init__(self):
        self.carts: dict[int, dict] = {}
        self.order_rows: dict[int, dict] = {}
        self.keys: dict[tuple[int, str], dict] = {}
        self.addresses: dict[int, int] = {}
        self.next_cart = 1
        self.next_item = 1
        self.next_order = 1
        self._lock = asyncio.Lock()

    def add_test_address(self, user_id: int, address_id: int) -> None:
        self.addresses[address_id] = user_id

    async def address_belongs_to_user(self, user_id: int, address_id: int) -> bool:
        return self.addresses.get(address_id) == user_id

    async def create_cart(self, user_id: int, restaurant_id: str) -> dict:
        cart = {
            "id": self.next_cart,
            "user_id": user_id,
            "restaurant_id": restaurant_id,
            "status": "OPEN",
            "items": [],
        }
        self.next_cart += 1
        self.carts[cart["id"]] = cart
        return cart

    async def get_cart(self, user_id: int, cart_id: int) -> dict:
        cart = self.carts.get(cart_id)
        if cart is None:
            raise NotFound("Cart not found")
        if cart["user_id"] != user_id:
            raise Forbidden("Cart belongs to another user")
        return cart

    async def save_cart(self, cart: dict) -> None:
        for item in cart["items"]:
            if item.get("id") is None:
                item["id"] = self.next_item
                self.next_item += 1
        self.carts[cart["id"]] = cart

    async def orders(self, user_id: int) -> list[dict]:
        return [o for o in self.order_rows.values() if o["user_id"] == user_id]

    async def order(self, user_id: int, order_id: int) -> dict:
        order = self.order_rows.get(order_id)
        if order is None:
            raise NotFound("Order not found")
        if order["user_id"] != user_id:
            raise Forbidden("Order belongs to another user")
        return order

    async def confirm(
        self,
        cart: dict,
        user_id: int,
        key: str,
        preview: dict,
        address_id: int | None = None,
    ) -> dict:
        async with self._lock:
            existing = self.keys.get((user_id, key))
            if existing is not None:
                if existing["cart_id"] != cart["id"]:
                    raise Conflict("Idempotency key belongs to another cart")
                return existing
            stored_cart = self.carts.get(cart["id"])
            if stored_cart is None:
                raise NotFound("Cart not found")
            if stored_cart["user_id"] != user_id:
                raise Forbidden("Cart belongs to another user")
            if stored_cart["status"] != "OPEN":
                raise Conflict("Cart is not open")
            if self.addresses.get(address_id) != user_id:
                raise NotFound("User address not found")
            order = {
                "id": self.next_order,
                "cart_id": cart["id"],
                "user_id": user_id,
                "status": INITIAL_ORDER_STATUS,
                "items": preview["items"],
                "subtotal": preview["subtotal"],
                "total": preview["total"],
                "simulated": True,
                "status_history": [
                    {
                        "previous_status": None,
                        "status": INITIAL_ORDER_STATUS,
                        "source": "explicit_user_confirmation",
                        "at": datetime.now(timezone.utc).isoformat(),
                    }
                ],
            }
            self.next_order += 1
            self.order_rows[order["id"]] = order
            self.keys[(user_id, key)] = order
            stored_cart["status"] = "ORDERED"
            return order

    async def find_confirmation(self, user_id: int, key: str) -> dict | None:
        return self.keys.get((user_id, key))

    async def update_order_status(
        self,
        user_id: int,
        order_id: int,
        new_status: str,
        *,
        source: str = "api",
    ) -> dict:
        async with self._lock:
            order = await self.order(user_id, order_id)
            previous, target = validate_order_transition(order["status"], new_status)
            order["status"] = target
            order["status_history"].append(
                {
                    "previous_status": previous,
                    "status": target,
                    "source": source,
                    "at": datetime.now(timezone.utc).isoformat(),
                }
            )
            self.order_rows[order_id] = order
            return order


class SQLAlchemyRepository:
    """PostgreSQL-backed repository; no memory fallback is provided."""

    test_only = False

    def __init__(self, session):
        self.session = session

    async def _cart(self, user_id: int, cart_id: int, *, for_update: bool = False):
        from sqlalchemy import select
        from app.models.commerce import Cart

        stmt = select(Cart).where(Cart.id == cart_id)
        if for_update:
            stmt = stmt.with_for_update()
        row = await self.session.scalar(stmt)
        if row is None:
            raise NotFound("Cart not found")
        if row.user_id != user_id:
            raise Forbidden("Cart belongs to another user")
        return row

    async def _order_row(self, user_id: int, order_id: int, *, for_update: bool = False):
        from sqlalchemy import select
        from app.models.commerce import Order

        stmt = select(Order).where(Order.id == order_id)
        if for_update:
            stmt = stmt.with_for_update()
        row = await self.session.scalar(stmt)
        if row is None:
            raise NotFound("Order not found")
        if row.user_id != user_id:
            raise Forbidden("Order belongs to another user")
        return row

    async def create_cart(self, user_id: int, restaurant_id: str) -> dict:
        from app.models.commerce import Cart

        row = Cart(user_id=user_id, restaurant_id=restaurant_id)
        self.session.add(row)
        await self.session.flush()
        return {
            "id": row.id,
            "user_id": user_id,
            "restaurant_id": restaurant_id,
            "status": "OPEN",
            "items": [],
        }

    async def get_cart(self, user_id: int, cart_id: int) -> dict:
        from sqlalchemy import select
        from app.models.commerce import CartItem

        row = await self._cart(user_id, cart_id)
        items = (
            await self.session.scalars(select(CartItem).where(CartItem.cart_id == cart_id))
        ).all()
        return {
            "id": row.id,
            "user_id": user_id,
            "restaurant_id": row.restaurant_id,
            "status": row.status,
            "items": [
                {
                    "id": x.id,
                    "dish_id": x.dish_id,
                    "quantity": x.quantity,
                    "unit_price": float(x.unit_price),
                }
                for x in items
            ],
        }

    async def save_cart(self, cart: dict) -> None:
        from sqlalchemy import select
        from app.models.commerce import CartItem

        rows = (
            await self.session.scalars(select(CartItem).where(CartItem.cart_id == cart["id"]))
        ).all()
        existing = {x.id: x for x in rows}
        retained = set()
        for item in cart["items"]:
            row = existing.get(item.get("id")) if item.get("id") else None
            if row is None:
                row = CartItem(
                    cart_id=cart["id"],
                    dish_id=item["dish_id"],
                    quantity=item["quantity"],
                    unit_price=item["unit_price"],
                )
                self.session.add(row)
            else:
                row.quantity = item["quantity"]
            await self.session.flush()
            item["id"] = row.id
            retained.add(row.id)
        for ident, row in existing.items():
            if ident not in retained:
                await self.session.delete(row)
        await self.session.flush()

    async def orders(self, user_id: int) -> list[dict]:
        from sqlalchemy import select
        from app.models.commerce import Order

        rows = (
            await self.session.scalars(select(Order).where(Order.user_id == user_id))
        ).all()
        return [await self.order(user_id, x.id) for x in rows]

    async def order(self, user_id: int, order_id: int) -> dict:
        from sqlalchemy import select
        from app.models.commerce import OrderItem, OrderStatusHistory

        row = await self._order_row(user_id, order_id)
        items = (
            await self.session.scalars(select(OrderItem).where(OrderItem.order_id == order_id))
        ).all()
        hist = (
            await self.session.scalars(
                select(OrderStatusHistory)
                .where(OrderStatusHistory.order_id == order_id)
                .order_by(OrderStatusHistory.id)
            )
        ).all()
        return {
            "id": row.id,
            "cart_id": row.cart_id,
            "user_id": row.user_id,
            "status": row.status.lower(),
            "subtotal": float(row.subtotal),
            "total": float(row.total),
            "simulated": True,
            "items": [
                {
                    "dish_id": i.dish_id,
                    "quantity": i.quantity,
                    "unit_price": float(i.unit_price),
                    "item_total": float(i.item_total),
                }
                for i in items
            ],
            "status_history": [
                {
                    "previous_status": h.previous_status.lower() if h.previous_status else None,
                    "status": h.new_status.lower(),
                    "source": h.source,
                    "at": h.changed_at.isoformat(),
                }
                for h in hist
            ],
        }

    async def address_belongs_to_user(self, user_id: int, address_id: int) -> bool:
        from sqlalchemy import select
        from app.models.user import UserAddress

        address = await self.session.scalar(
            select(UserAddress.id).where(
                UserAddress.id == address_id, UserAddress.user_id == user_id
            )
        )
        return address is not None

    async def confirm(
        self,
        cart: dict,
        user_id: int,
        key: str,
        preview: dict,
        address_id: int | None = None,
    ) -> dict:
        from sqlalchemy import select
        from sqlalchemy.exc import IntegrityError
        from app.models.commerce import (
            Order,
            OrderConfirmation,
            OrderItem,
            OrderStatusHistory,
        )
        from app.models.user import UserAddress

        existing = await self.session.scalar(
            select(Order).where(Order.user_id == user_id, Order.idempotency_key == key)
        )
        if existing is not None:
            if existing.cart_id != cart["id"]:
                raise Conflict("Idempotency key belongs to another cart")
            return await self.order(user_id, existing.id)

        cartrow = await self._cart(user_id, cart["id"], for_update=True)

        # Re-check idempotency after acquiring the cart lock so concurrent
        # waiters replay the winning order instead of failing on status='ORDERED'.
        existing = await self.session.scalar(
            select(Order).where(Order.user_id == user_id, Order.idempotency_key == key)
        )
        if existing is not None:
            if existing.cart_id != cart["id"]:
                raise Conflict("Idempotency key belongs to another cart")
            return await self.order(user_id, existing.id)

        if cartrow.status != "OPEN":
            raise Conflict("Cart is not open")

        address = await self.session.scalar(
            select(UserAddress).where(
                UserAddress.id == address_id, UserAddress.user_id == user_id
            )
        )
        if address is None:
            raise NotFound("User address not found")

        try:
            async with self.session.begin_nested():
                order = Order(
                    user_id=user_id,
                    cart_id=cart["id"],
                    address_id=address_id,
                    status=INITIAL_ORDER_STATUS.upper(),
                    subtotal=preview["subtotal"],
                    total=preview["total"],
                    confirmation_required=False,
                    confirmation_granted_at=datetime.now(timezone.utc),
                    idempotency_key=key,
                )
                self.session.add(order)
                await self.session.flush()
                for item in preview["items"]:
                    self.session.add(
                        OrderItem(
                            order_id=order.id,
                            dish_id=item["dish_id"],
                            quantity=item["quantity"],
                            unit_price=item["unit_price"],
                            item_total=item["line_total"],
                        )
                    )
                self.session.add(
                    OrderStatusHistory(
                        order_id=order.id,
                        previous_status=None,
                        new_status=INITIAL_ORDER_STATUS.upper(),
                        source="explicit_user_confirmation",
                    )
                )
                self.session.add(
                    OrderConfirmation(
                        order_id=order.id,
                        user_id=user_id,
                        confirmed=True,
                        confirmation_method="explicit_api",
                        confirmation_reference=key,
                    )
                )
                cartrow.status = "ORDERED"
                await self.session.flush()
        except IntegrityError as exc:
            replayed = await self.session.scalar(
                select(Order).where(
                    Order.user_id == user_id, Order.idempotency_key == key
                )
            )
            if replayed is not None:
                if replayed.cart_id != cart["id"]:
                    raise Conflict("Idempotency key belongs to another cart") from exc
                return await self.order(user_id, replayed.id)
            raise Conflict("Order confirmation conflicted with an existing order") from exc

        return await self.order(user_id, order.id)

    async def find_confirmation(self, user_id: int, key: str) -> dict | None:
        from sqlalchemy import select
        from app.models.commerce import Order

        row = await self.session.scalar(
            select(Order).where(Order.user_id == user_id, Order.idempotency_key == key)
        )
        return await self.order(user_id, row.id) if row else None

    async def update_order_status(
        self,
        user_id: int,
        order_id: int,
        new_status: str,
        *,
        source: str = "api",
    ) -> dict:
        from app.models.commerce import OrderStatusHistory

        row = await self._order_row(user_id, order_id, for_update=True)
        previous, target = validate_order_transition(row.status, new_status)
        async with self.session.begin_nested():
            row.status = target.upper()
            self.session.add(
                OrderStatusHistory(
                    order_id=row.id,
                    previous_status=previous.upper(),
                    new_status=target.upper(),
                    source=source,
                )
            )
            await self.session.flush()
        return await self.order(user_id, row.id)


class CommerceService:
    transitions = ORDER_TRANSITIONS

    def __init__(self, repo: Repository):
        self.repo = repo

    def _valid_dish(self, dish_id: str, restaurant_id: str) -> dict:
        dish = catalogue.get_dish(dish_id)
        restaurant = catalogue.get_restaurant(restaurant_id)
        if dish is None:
            raise NotFound("Dish not found")
        if restaurant is None or not restaurant["is_open"]:
            raise Conflict("Restaurant is unavailable")
        if dish["restaurant_id"] != restaurant_id:
            raise Conflict("Cross-restaurant carts are not allowed")
        return dish

    async def create_cart(self, user_id: int, restaurant_id: str) -> dict:
        r = catalogue.get_restaurant(restaurant_id)
        if r is None:
            raise NotFound("Restaurant not found")
        if not r["is_open"]:
            raise Conflict("Restaurant is closed")
        return await self.repo.create_cart(user_id, restaurant_id)

    def _priced(self, cart: dict) -> dict:
        items = []
        total = Decimal("0")
        for x in cart["items"]:
            d = self._valid_dish(x["dish_id"], cart["restaurant_id"])
            price = Decimal(str(d["price"]))
            line = price * x["quantity"]
            total += line
            items.append(
                {
                    "id": x.get("id"),
                    "dish_id": d["id"],
                    "name": d["name"],
                    "quantity": x["quantity"],
                    "unit_price": float(price),
                    "line_total": float(line),
                }
            )
        return {
            **cart,
            "items": items,
            "subtotal": float(total),
            "warnings": [
                "Allergen and ingredient information is incomplete; not certified safe."
            ],
        }

    async def cart(self, user_id: int, cart_id: int) -> dict:
        return self._priced(await self.repo.get_cart(user_id, cart_id))

    async def add(self, user_id: int, cart_id: int, dish_id: str, quantity: int) -> dict:
        if not 1 <= quantity <= 50:
            raise Conflict("Quantity must be between 1 and 50")
        c = await self.repo.get_cart(user_id, cart_id)
        if c["status"] != "OPEN":
            raise Conflict("Cart is not open")
        d = self._valid_dish(dish_id, c["restaurant_id"])
        old = next((x for x in c["items"] if x["dish_id"] == dish_id), None)
        if old:
            old["quantity"] += quantity
        else:
            c["items"].append(
                {
                    "id": None,
                    "dish_id": dish_id,
                    "quantity": quantity,
                    "unit_price": float(d["price"]),
                }
            )
        if any(x["quantity"] > 50 for x in c["items"]):
            raise Conflict("Item quantity cannot exceed 50")
        await self.repo.save_cart(c)
        return self._priced(c)

    async def update(
        self, user_id: int, cart_id: int, item_id: int, quantity: int
    ) -> dict:
        if not 1 <= quantity <= 50:
            raise Conflict("Quantity must be between 1 and 50")
        c = await self.repo.get_cart(user_id, cart_id)
        x = next((x for x in c["items"] if x.get("id") == item_id), None)
        if x is None:
            raise NotFound("Cart item not found")
        x["quantity"] = quantity
        await self.repo.save_cart(c)
        return self._priced(c)

    async def remove(self, user_id: int, cart_id: int, item_id: int) -> dict:
        c = await self.repo.get_cart(user_id, cart_id)
        kept = [x for x in c["items"] if x.get("id") != item_id]
        if len(kept) == len(c["items"]):
            raise NotFound("Cart item not found")
        c["items"] = kept
        await self.repo.save_cart(c)
        return self._priced(c)

    async def clear(self, user_id: int, cart_id: int) -> dict:
        c = await self.repo.get_cart(user_id, cart_id)
        c["items"] = []
        await self.repo.save_cart(c)
        return self._priced(c)

    async def checkout(self, user_id: int, cart_id: int) -> dict:
        c = await self.repo.get_cart(user_id, cart_id)
        if c["status"] != "OPEN" or not c["items"]:
            raise Conflict("Cart must be open and nonempty")
        p = self._priced(c)
        return {
            "cart_id": cart_id,
            "items": p["items"],
            "subtotal": p["subtotal"],
            "total": p["subtotal"],
            "requires_explicit_confirmation": True,
            "order_created": False,
            "simulated": True,
            "warnings": p["warnings"],
        }

    async def confirm(
        self,
        user_id: int,
        cart_id: int,
        key: str,
        explicit: bool,
        address_id: int | None = None,
    ) -> dict:
        if not explicit:
            raise Conflict("Explicit confirmation is required")
        prior = await self.repo.find_confirmation(user_id, key)
        if prior:
            if prior.get("cart_id") != cart_id:
                raise Conflict("Idempotency key belongs to another cart")
            return prior
        preview = await self.checkout(user_id, cart_id)
        return await self.repo.confirm(
            await self.repo.get_cart(user_id, cart_id),
            user_id,
            key,
            preview,
            address_id,
        )

    async def transition(
        self,
        user_id: int,
        order_id: int,
        status: str,
        *,
        source: str = "api",
    ) -> dict:
        return await self.repo.update_order_status(
            user_id, order_id, status, source=source
        )
