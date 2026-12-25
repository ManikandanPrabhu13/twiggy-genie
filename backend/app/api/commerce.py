from fastapi import APIRouter, Depends, Header, HTTPException

from app.core.database import _session_factory
from app.schemas.commerce import CartCreate, CartItemInput, ConfirmInput, QuantityInput
from app.services.commerce import CommerceService, SQLAlchemyRepository, CommerceError

router = APIRouter(prefix="/api", tags=["commerce"])


async def owner_id(x_user_id: int = Header(..., ge=1)) -> int:
    """Temporary identity boundary; production authentication is not implemented."""
    return x_user_id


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
