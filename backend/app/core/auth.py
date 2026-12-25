"""Lightweight bearer-token authentication & in-memory eval/profile store.

Uses HMAC-SHA256 signed tokens via the standard library so no extra JWT
dependency is required. Never logs or embeds secrets.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import threading
import time
from dataclasses import dataclass, field
from typing import Any

from app.core.config import settings

VALID_DIETS: frozenset[str] = frozenset({"veg", "jain", "eggetarian", "nonveg"})


@dataclass
class UserProfile:
    user_id: int
    diet: str = "veg"
    allergens: list[str] = field(default_factory=list)
    city: str = "Pune"
    budget: float = 500.0
    address: str = ""
    lat: float | None = None
    lng: float | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "user_id": self.user_id,
            "diet": self.diet,
            "allergens": list(self.allergens),
            "city": self.city,
            "budget": self.budget,
            "address": self.address,
            "lat": self.lat,
            "lng": self.lng,
        }


class EvalUserStore:
    """Thread-safe in-memory store for fresh eval/demo users and profiles."""

    def __init__(self, start_id: int = 1000):
        self._lock = threading.Lock()
        self._next_id = start_id
        self._profiles: dict[int, UserProfile] = {}

    def create_user(
        self,
        *,
        diet: str = "veg",
        allergens: list[str] | None = None,
        city: str = "Pune",
        budget: float = 500.0,
        address: str = "",
        lat: float | None = None,
        lng: float | None = None,
    ) -> UserProfile:
        norm_diet = diet.strip().lower()
        if norm_diet not in VALID_DIETS:
            raise ValueError(f"Invalid diet '{diet}'. Must be one of {sorted(VALID_DIETS)}.")
        norm_allergens = sorted({a.strip().lower() for a in (allergens or []) if a.strip()})
        with self._lock:
            uid = self._next_id
            self._next_id += 1
            profile = UserProfile(
                user_id=uid,
                diet=norm_diet,
                allergens=norm_allergens,
                city=city.strip(),
                budget=float(budget),
                address=address.strip(),
                lat=lat,
                lng=lng,
            )
            self._profiles[uid] = profile
            return profile

    def get(self, user_id: int) -> UserProfile | None:
        with self._lock:
            return self._profiles.get(user_id)

    def update(self, user_id: int, **fields: Any) -> UserProfile:
        with self._lock:
            profile = self._profiles.get(user_id)
            if profile is None:
                raise LookupError(f"User profile {user_id} not found.")
            if "diet" in fields and fields["diet"] is not None:
                norm_diet = str(fields["diet"]).strip().lower()
                if norm_diet not in VALID_DIETS:
                    raise ValueError(f"Invalid diet '{norm_diet}'.")
                profile.diet = norm_diet
            if "allergens" in fields and fields["allergens"] is not None:
                profile.allergens = sorted(
                    {str(a).strip().lower() for a in fields["allergens"] if str(a).strip()}
                )
            if "city" in fields and fields["city"] is not None:
                profile.city = str(fields["city"]).strip()
            if "budget" in fields and fields["budget"] is not None:
                profile.budget = float(fields["budget"])
            if "address" in fields and fields["address"] is not None:
                profile.address = str(fields["address"]).strip()
            if "lat" in fields:
                profile.lat = fields["lat"]
            if "lng" in fields:
                profile.lng = fields["lng"]
            return profile


eval_user_store = EvalUserStore()


def _b64url_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _b64url_decode(data: str) -> bytes:
    padding = "=" * (-len(data) % 4)
    return base64.urlsafe_b64decode(data + padding)


def create_bearer_token(user_id: int, *, ttl_seconds: int | None = None) -> str:
    """Mint an HMAC-SHA256 signed bearer token bound to user_id."""
    ttl = ttl_seconds if ttl_seconds is not None else settings.token_expiry_seconds
    now = int(time.time())
    payload = {"sub": user_id, "iat": now, "exp": now + ttl}
    encoded = _b64url_encode(json.dumps(payload, separators=(",", ":")).encode("utf-8"))
    sig = hmac.new(
        settings.secret_key.encode("utf-8"),
        encoded.encode("ascii"),
        hashlib.sha256,
    ).digest()
    return f"{encoded}.{_b64url_encode(sig)}"


def verify_bearer_token(token: str) -> int:
    """Verify signature and expiry of a bearer token and return user_id."""
    parts = (token or "").split(".")
    if len(parts) != 2:
        raise ValueError("Malformed bearer token.")
    encoded, provided_sig = parts
    expected_sig = _b64url_encode(
        hmac.new(
            settings.secret_key.encode("utf-8"),
            encoded.encode("ascii"),
            hashlib.sha256,
        ).digest()
    )
    if not hmac.compare_digest(provided_sig, expected_sig):
        raise ValueError("Invalid token signature.")
    try:
        payload = json.loads(_b64url_decode(encoded).decode("utf-8"))
    except Exception as exc:
        raise ValueError("Invalid token payload.") from exc
    if int(payload.get("exp", 0)) <= int(time.time()):
        raise ValueError("Token has expired.")
    sub = payload.get("sub")
    if isinstance(sub, bool) or not isinstance(sub, int) or sub < 1:
        raise ValueError("Invalid token subject.")
    return sub
