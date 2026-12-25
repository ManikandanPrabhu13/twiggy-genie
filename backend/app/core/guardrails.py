"""Deterministic ETA calculation & single-use confirmation tokens (M2/M3/M5)."""

from __future__ import annotations

import hashlib
import json
import math
import threading
import time
import uuid
from dataclasses import dataclass
from typing import Any

HIGH_VALUE_ORDER_THRESHOLD = 2000.0
DEFAULT_CONFIRMATION_TTL_SECONDS = 300
AVERAGE_URBAN_SPEED_KMH = 20.0


def haversine_km(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    """Great-circle distance in kilometers between two coordinates."""
    r = 6371.0
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lng2 - lng1)
    a = (
        math.sin(dphi / 2.0) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2.0) ** 2
    )
    return 2.0 * r * math.asin(min(1.0, math.sqrt(a)))


def estimate_eta_minutes(
    prep_minutes: int,
    restaurant_lat: float,
    restaurant_lng: float,
    user_lat: float,
    user_lng: float,
    *,
    speed_kmh: float = AVERAGE_URBAN_SPEED_KMH,
) -> dict[str, Any]:
    """Return heuristic ETA = prep_minutes + distance-based travel time (estimate only)."""
    distance_km = haversine_km(restaurant_lat, restaurant_lng, user_lat, user_lng)
    travel_minutes = max(1, math.ceil((distance_km / max(speed_kmh, 1.0)) * 60.0))
    return {
        "prep_minutes": int(prep_minutes),
        "distance_km": round(distance_km, 2),
        "travel_minutes": travel_minutes,
        "eta_minutes": int(prep_minutes) + travel_minutes,
        "speed_kmh_assumption": speed_kmh,
        "is_estimate": True,
        "note": "Heuristic estimate based on straight-line distance and average urban speed; not live traffic routing.",
    }


def cart_fingerprint(cart_or_preview: dict[str, Any]) -> str:
    """Compute a canonical SHA-256 fingerprint of cart contents and pricing.

    Binds confirmation IDs to exact dish IDs, quantities, unit prices,
    restaurant ID, and total — not merely the total amount.
    """
    items = [
        {
            "dish_id": str(item.get("dish_id", "")),
            "quantity": int(item.get("quantity", 0)),
            "unit_price": round(float(item.get("unit_price", 0.0)), 2),
        }
        for item in (cart_or_preview.get("items") or [])
    ]
    items.sort(key=lambda x: (x["dish_id"], x["quantity"], x["unit_price"]))
    canonical = {
        "restaurant_id": str(cart_or_preview.get("restaurant_id", "")),
        "items": items,
        "total": round(float(cart_or_preview.get("total", cart_or_preview.get("subtotal", 0.0))), 2),
    }
    raw = json.dumps(canonical, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


@dataclass
class ConfirmationRecord:
    confirmation_id: str
    user_id: int
    cart_id: int
    total: float
    fingerprint: str
    expires_at: float
    used: bool = False


class ConfirmationStore:
    """Thread-safe single-use, expiring confirmation ID registry for place_order."""

    def __init__(self, *, ttl_seconds: int = DEFAULT_CONFIRMATION_TTL_SECONDS):
        self._ttl_seconds = ttl_seconds
        self._lock = threading.Lock()
        self._records: dict[str, ConfirmationRecord] = {}

    def issue(
        self,
        *,
        user_id: int,
        cart_id: int,
        total: float,
        fingerprint: str = "",
        ttl_seconds: int | None = None,
    ) -> ConfirmationRecord:
        cid = f"conf_{uuid.uuid4().hex}"
        ttl = self._ttl_seconds if ttl_seconds is None else ttl_seconds
        rec = ConfirmationRecord(
            confirmation_id=cid,
            user_id=user_id,
            cart_id=cart_id,
            total=float(total),
            fingerprint=fingerprint,
            expires_at=time.time() + ttl,
        )
        with self._lock:
            self._records[cid] = rec
        return rec

    def _validate_locked(
        self,
        confirmation_id: str,
        *,
        user_id: int,
        cart_id: int,
        expected_total: float | None = None,
        expected_fingerprint: str | None = None,
    ) -> ConfirmationRecord:
        if not confirmation_id or not isinstance(confirmation_id, str):
            raise ValueError("Missing confirmation_id. Call preview_order first.")
        rec = self._records.get(confirmation_id)
        if rec is None:
            raise ValueError("Invalid confirmation_id.")
        if rec.used:
            raise ValueError("confirmation_id has already been used.")
        if rec.expires_at < time.time():
            raise ValueError("confirmation_id has expired. Call preview_order again.")
        if rec.user_id != user_id or rec.cart_id != cart_id:
            raise ValueError("confirmation_id does not match this user or cart.")
        if expected_total is not None and abs(rec.total - float(expected_total)) > 0.01:
            raise ValueError("Cart total changed after preview_order. Preview again.")
        if expected_fingerprint is not None and rec.fingerprint and rec.fingerprint != expected_fingerprint:
            raise ValueError("Cart contents or pricing changed after preview_order. Preview again.")
        return rec

    def validate(
        self,
        confirmation_id: str,
        *,
        user_id: int,
        cart_id: int,
        expected_total: float | None = None,
        expected_fingerprint: str | None = None,
    ) -> ConfirmationRecord:
        """Validate without consuming so failed downstream checks don't burn a token."""
        with self._lock:
            return self._validate_locked(
                confirmation_id,
                user_id=user_id,
                cart_id=cart_id,
                expected_total=expected_total,
                expected_fingerprint=expected_fingerprint,
            )

    def consume(
        self,
        confirmation_id: str,
        *,
        user_id: int,
        cart_id: int,
        expected_total: float | None = None,
        expected_fingerprint: str | None = None,
    ) -> ConfirmationRecord:
        """Validate and atomically mark a confirmation ID as used."""
        with self._lock:
            rec = self._validate_locked(
                confirmation_id,
                user_id=user_id,
                cart_id=cart_id,
                expected_total=expected_total,
                expected_fingerprint=expected_fingerprint,
            )
            rec.used = True
            return rec


confirmation_store = ConfirmationStore()
