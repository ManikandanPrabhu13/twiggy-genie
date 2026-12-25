"""Authentication, eval token minting, and user profile routes (M1)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Header, HTTPException
from pydantic import BaseModel, Field

from app.core.auth import (
    create_bearer_token,
    eval_user_store,
    verify_bearer_token,
)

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


@router.post("/eval/token", response_model=EvalTokenResponse)
async def mint_eval_token(body: EvalTokenRequest) -> EvalTokenResponse:
    """Create a fresh isolated evaluation user and return a usable bearer token."""
    try:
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
        profile = eval_user_store.update(
            user_id,
            **body.model_dump(exclude_unset=True),
        )
    except LookupError as exc:
        raise HTTPException(404, "Authenticated user profile not found.") from exc
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    return profile.to_dict()
