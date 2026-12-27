"""Delivery ETA computation using Haversine distance + prep time + dispatch buffer.

Never invents coordinates: when restaurant or delivery coordinates are missing,
returns None so callers can report ETA honestly as unavailable.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any

EARTH_RADIUS_KM = 6371.0
DEFAULT_TRAVEL_SPEED_KMH = 22.0
DEFAULT_DISPATCH_BUFFER_MINUTES = 5
DEFAULT_PREP_MINUTES = 15


@dataclass(frozen=True)
class DeliveryETA:
    distance_km: float
    prep_minutes: int
    dispatch_buffer_minutes: int
    travel_minutes: int
    total_eta_minutes: int

    def to_dict(self) -> dict[str, Any]:
        return {
            "distance_km": self.distance_km,
            "prep_minutes": self.prep_minutes,
            "dispatch_buffer_minutes": self.dispatch_buffer_minutes,
            "travel_minutes": self.travel_minutes,
            "total_eta_minutes": self.total_eta_minutes,
            "basis": "haversine_distance_plus_prep_and_dispatch",
        }


def haversine_km(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    """Return great-circle distance in kilometers between two lat/lng points."""
    p1 = math.radians(lat1)
    p2 = math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lng2 - lng1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
    return EARTH_RADIUS_KM * c


def compute_delivery_eta(
    *,
    restaurant_lat: float | None,
    restaurant_lng: float | None,
    delivery_lat: float | None,
    delivery_lng: float | None,
    prep_minutes: int | None = None,
    speed_kmh: float = DEFAULT_TRAVEL_SPEED_KMH,
    dispatch_buffer_minutes: int = DEFAULT_DISPATCH_BUFFER_MINUTES,
) -> DeliveryETA | None:
    """Compute separated ETA components, or None if coordinates are missing."""
    if (
        restaurant_lat is None
        or restaurant_lng is None
        or delivery_lat is None
        or delivery_lng is None
    ):
        return None
    if speed_kmh <= 0:
        raise ValueError("speed_kmh must be positive")
    dist_km = round(haversine_km(restaurant_lat, restaurant_lng, delivery_lat, delivery_lng), 2)
    prep = int(prep_minutes) if prep_minutes is not None else DEFAULT_PREP_MINUTES
    travel = max(1, math.ceil((dist_km / speed_kmh) * 60.0)) if dist_km > 0 else 0
    total = prep + int(dispatch_buffer_minutes) + travel
    return DeliveryETA(
        distance_km=dist_km,
        prep_minutes=prep,
        dispatch_buffer_minutes=int(dispatch_buffer_minutes),
        travel_minutes=travel,
        total_eta_minutes=total,
    )
