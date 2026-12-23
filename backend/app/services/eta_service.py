"""Haversine distance and ETA calculator using documented speed & city centroids."""

import math

from app.core.config import get_settings
from app.core.normalization import DEFAULT_CITY_COORDS, normalize_city


def haversine_km(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    """Compute great-circle distance in kilometers between two WGS84 points."""
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lng2 - lng1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return r * 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))


def resolve_user_location(
    *,
    address_lat: float | None,
    address_lng: float | None,
    address_text: str | None,
    profile_city: str,
) -> tuple[float, float, str, str]:
    """Return `(lat, lng, text, source)`. Falls back to documented city centroid if no address."""
    if address_lat is not None and address_lng is not None:
        return address_lat, address_lng, address_text or f"Saved address ({profile_city})", "saved_address"

    city = normalize_city(profile_city) or "Bengaluru"
    lat, lng = DEFAULT_CITY_COORDS.get(city, DEFAULT_CITY_COORDS["Bengaluru"])
    return lat, lng, f"Default {city} center ({lat:.4f}, {lng:.4f})", "city_centroid"


def calculate_eta_minutes(
    *,
    max_prep_minutes: int,
    rest_lat: float,
    rest_lng: float,
    user_lat: float,
    user_lng: float,
    speed_kmh: float | None = None,
) -> tuple[int, float]:
    """ETA = max(prep_minutes) + ceil(haversine_km / (speed_kmh / 60))."""
    settings = get_settings()
    speed = speed_kmh if speed_kmh is not None else settings.delivery_speed_kmh
    dist_km = haversine_km(rest_lat, rest_lng, user_lat, user_lng)
    travel_minutes = (dist_km / speed) * 60.0 if speed > 0 else 0.0
    total_eta = max(1, int(math.ceil(max_prep_minutes + travel_minutes)))
    return total_eta, round(dist_km, 2)
