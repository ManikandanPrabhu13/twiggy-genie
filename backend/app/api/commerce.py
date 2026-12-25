from fastapi import APIRouter, Depends, Header, HTTPException

from app.core.auth import verify_bearer_token
from app.core.config import settings
from app.core.database import _session_factory
from app.schemas.commerce import CartCreate, CartItemInput, ConfirmInput, QuantityInput
from app.services.commerce import CommerceService, SQLAlchemyRepository, CommerceError

router = APIRouter(prefix="/api", tags=["commerce"])


async def owner_id(
    authorization: str | None = Header(default=None),
    x_user_id: int | None = Header(default=None, ge=1),
) -> int:
    """Authenticate caller via Bearer token.

    Production strictly requires Authorization: Bearer <token> and rejects
    caller-controlled X-User-ID headers. Local development allows X-User-ID
    only when APP_ENV != 'production' and no Bearer header is supplied.
    """
    if authorization and authorization.lower().startswith("bearer "):
        try:
            return verify_bearer_token(authorization[7:].strip())
        except ValueError as exc:
            raise HTTPException(401, str(exc)) from exc
    if settings.app_env.strip().lower() != "production" and x_user_id is not None:
        return x_user_id
    raise HTTPException(401, "Missing or invalid Authorization bearer token.")


async def get_service():
    if _session_factory is None:
        raise HTTPException(503, "Persistent commerce is unavailable: DATABASE_URL is not configured")
    async with _session_factory() as session:
        try:
            yield CommerceService(SQLAlchemyRepository(session))
            await session.commit()
        except CommerceError:
            await session.rollback(); raise
        except Exception as exc:
            await session.rollback()
            raise HTTPException(503, "Commerce persistence operation failed") from exc


def translate(exc: CommerceError):
    raise HTTPException(exc.status_code, str(exc))


@router.post("/carts")
async def create_cart(body: CartCreate, user_id: int = Depends(owner_id), svc: CommerceService = Depends(get_service)):
    try: return await svc.create_cart(user_id, body.restaurant_id)
    except CommerceError as exc: translate(exc)


@router.get("/carts/{cart_id}")
async def get_cart(cart_id: int, user_id: int = Depends(owner_id), svc: CommerceService = Depends(get_service)):
    try: return await svc.cart(user_id, cart_id)
    except CommerceError as exc: translate(exc)


@router.post("/carts/{cart_id}/items")
async def add_item(cart_id: int, body: CartItemInput, user_id: int = Depends(owner_id), svc: CommerceService = Depends(get_service)):
    try: return await svc.add(user_id, cart_id, body.dish_id, body.quantity)
    except CommerceError as exc: translate(exc)


@router.patch("/carts/{cart_id}/items/{item_id}")
async def update_item(cart_id:int,item_id:int,body:QuantityInput,user_id:int=Depends(owner_id),svc:CommerceService=Depends(get_service)):
    try: return await svc.update(user_id,cart_id,item_id,body.quantity)
    except CommerceError as exc: translate(exc)


@router.delete("/carts/{cart_id}/items/{item_id}")
async def remove_item(cart_id:int,item_id:int,user_id:int=Depends(owner_id),svc:CommerceService=Depends(get_service)):
    try: return await svc.remove(user_id,cart_id,item_id)
    except CommerceError as exc: translate(exc)


@router.delete("/carts/{cart_id}/items")
async def clear_cart(cart_id:int,user_id:int=Depends(owner_id),svc:CommerceService=Depends(get_service)):
    try: return await svc.clear(user_id,cart_id)
    except CommerceError as exc: translate(exc)


@router.post("/carts/{cart_id}/validate")
@router.post("/carts/{cart_id}/checkout")
async def checkout(cart_id:int,user_id:int=Depends(owner_id),svc:CommerceService=Depends(get_service)):
    try: return await svc.checkout(user_id,cart_id)
    except CommerceError as exc: translate(exc)


@router.post("/carts/{cart_id}/confirm")
async def confirm(cart_id:int,body:ConfirmInput,user_id:int=Depends(owner_id),svc:CommerceService=Depends(get_service)):
    try: return await svc.confirm(user_id,cart_id,body.idempotency_key,body.explicit_confirmation,body.address_id)
    except CommerceError as exc: translate(exc)


@router.get("/orders")
async def history(user_id:int=Depends(owner_id),svc:CommerceService=Depends(get_service)):
    return await svc.repo.orders(user_id)


@router.get("/orders/{order_id}")
@router.get("/orders/{order_id}/tracking")
async def order(order_id:int,user_id:int=Depends(owner_id),svc:CommerceService=Depends(get_service)):
    try: return await svc.repo.order(user_id,order_id)
    except CommerceError as exc: translate(exc)


@router.post("/orders/{order_id}/cancel")
async def cancel(order_id:int,user_id:int=Depends(owner_id),svc:CommerceService=Depends(get_service)):
    try: return await svc.transition(user_id,order_id,"cancelled")
    except CommerceError as exc: translate(exc)


LIFECYCLE_NEXT = {
    "placed": "accepted",
    "accepted": "preparing",
    "preparing": "out_for_delivery",
    "out_for_delivery": "delivered",
}


@router.post("/orders/{order_id}/advance")
async def advance_order(order_id: int, user_id: int = Depends(owner_id), svc: CommerceService = Depends(get_service)):
    """Advance an order one step through PLACED -> ACCEPTED -> PREPARING -> OUT_FOR_DELIVERY -> DELIVERED."""
    try:
        current = await svc.repo.order(user_id, order_id)
        next_status = LIFECYCLE_NEXT.get(current["status"].lower())
        if next_status is None:
            raise HTTPException(409, f"Order in status '{current['status']}' cannot be advanced further.")
        return await svc.transition(user_id, order_id, next_status, source="lifecycle_simulator")
    except CommerceError as exc:
        translate(exc)
