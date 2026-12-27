"""Authentication, eval token minting, and user profile routes (M1)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Header, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select

from app.core import database as db
from app.core.auth import (
    create_bearer_token,
    eval_user_store,
    verify_bearer_token,
)
from app.core.config import settings
from app.core.persistence import SQLAlchemyUserProfileStore
from app.models.user import UserAddress

router = APIRouter(prefix="/api", tags=["auth"])


class EvalTokenRequest(BaseModel):
    diet: str = Field(..., pattern="^(veg|jain|eggetarian|nonveg)$")
    allergens: list[str] = Field(default_factory=list)
    city: str = Field(..., min_length=1, max_length=60)
    budget: float = Field(..., ge=0)
    address: str = Field(default="", max_length=300)
    lat: float | None = None
    lng: float | None = None


class EvalTokenResponse(BaseModel):
    token: str


class ProfileUpdateRequest(BaseModel):
    diet: str | None = Field(default=None, pattern="^(veg|jain|eggetarian|nonveg)$")
    allergens: list[str] | None = None
    city: str | None = Field(default=None, min_length=1, max_length=60)
    budget: float | None = Field(default=None, ge=0)
    address: str | None = Field(default=None, max_length=300)
    lat: float | None = None
    lng: float | None = None


def get_current_user_id(authorization: str | None = Header(default=None)) -> int:
    """Validate Authorization: Bearer <token> and return the authenticated user_id."""
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(401, "Missing or invalid Authorization bearer header.")
    token = authorization[7:].strip()
    try:
        return verify_bearer_token(token)
    except ValueError as exc:
        raise HTTPException(401, str(exc)) from exc


def _require_db_or_dev_fallback() -> bool:
    """Return True to use PostgreSQL, False for dev/test in-memory fallback."""
    if db._session_factory is not None:
        return True
    if settings.app_env.strip().lower() == "production":
        raise HTTPException(
            503,
            "Persistent user storage is unavailable: DATABASE_URL is required in production.",
        )
    return False


@router.post("/eval/token", response_model=EvalTokenResponse)
async def mint_eval_token(body: EvalTokenRequest) -> EvalTokenResponse:
    """Create a fresh isolated evaluation user and return a usable bearer token."""
    try:
        if _require_db_or_dev_fallback():
            assert db._session_factory is not None
            async with db._session_factory() as session:
                store = SQLAlchemyUserProfileStore(session)
                profile = await store.create_user(
                    diet=body.diet,
                    allergens=body.allergens,
                    city=body.city,
                    budget=body.budget,
                    address=body.address,
                )
                await session.commit()
        else:
            profile = eval_user_store.create_user(
                diet=body.diet,
                allergens=body.allergens,
                city=body.city,
                budget=body.budget,
                address=body.address,
                lat=body.lat,
                lng=body.lng,
            )
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    token = create_bearer_token(profile.user_id)
    return EvalTokenResponse(token=token)


@router.get("/profile")
async def get_profile(user_id: int = Depends(get_current_user_id)) -> dict:
    if _require_db_or_dev_fallback():
        assert db._session_factory is not None
        async with db._session_factory() as session:
            profile = await SQLAlchemyUserProfileStore(session).get(user_id)
    else:
        profile = eval_user_store.get(user_id)
    if profile is None:
        raise HTTPException(404, "Authenticated user profile not found.")
    return profile.to_dict()


@router.put("/profile")
async def update_profile(
    body: ProfileUpdateRequest,
    user_id: int = Depends(get_current_user_id),
) -> dict:
    try:
        updates = body.model_dump(exclude_unset=True)
        if _require_db_or_dev_fallback():
            assert db._session_factory is not None
            async with db._session_factory() as session:
                profile = await SQLAlchemyUserProfileStore(session).update(user_id, **updates)
                await session.commit()
        else:
            profile = eval_user_store.update(user_id, **updates)
    except LookupError as exc:
        raise HTTPException(404, "Authenticated user profile not found.") from exc
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    return profile.to_dict()


class AddressCreateRequest(BaseModel):
    label: str = Field(default="Home", min_length=1, max_length=60)
    address_line1: str = Field(..., min_length=1, max_length=300)
    city: str = Field(..., min_length=1, max_length=60)
    postal_code: str = Field(default="000000", min_length=1, max_length=20)
    is_default: bool = False


class AddressResponse(BaseModel):
    id: int
    label: str
    address_line1: str
    city: str
    postal_code: str
    is_default: bool


@router.get("/addresses", response_model=list[AddressResponse])
async def list_addresses(
    user_id: int = Depends(get_current_user_id),
) -> list[AddressResponse]:
    """Return only saved delivery addresses belonging to the authenticated user."""
    if not _require_db_or_dev_fallback():
        return []
    assert db._session_factory is not None
    async with db._session_factory() as session:
        rows = (
            await session.scalars(
                select(UserAddress)
                .where(UserAddress.user_id == user_id)
                .order_by(UserAddress.is_default.desc(), UserAddress.id.asc())
            )
        ).all()
        return [
            AddressResponse(
                id=row.id,
                label=row.label,
                address_line1=row.address_line1,
                city=row.city,
                postal_code=row.postal_code,
                is_default=bool(row.is_default),
            )
            for row in rows
        ]


@router.post("/addresses", response_model=AddressResponse, status_code=201)
async def create_address(
    body: AddressCreateRequest,
    user_id: int = Depends(get_current_user_id),
) -> AddressResponse:
    """Create a saved delivery address owned by the authenticated user."""
    if not _require_db_or_dev_fallback():
        raise HTTPException(
            503,
            "Persistent address storage requires DATABASE_URL.",
        )
    assert db._session_factory is not None
    async with db._session_factory() as session:
        row = UserAddress(
            user_id=user_id,
            label=body.label.strip(),
            address_line1=body.address_line1.strip(),
            city=body.city.strip(),
            postal_code=body.postal_code.strip(),
            is_default=body.is_default,
        )
        session.add(row)
        await session.commit()
        await session.refresh(row)
        return AddressResponse(
            id=row.id,
            label=row.label,
            address_line1=row.address_line1,
            city=row.city,
            postal_code=row.postal_code,
            is_default=bool(row.is_default),
        )
