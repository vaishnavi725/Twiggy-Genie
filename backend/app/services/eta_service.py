"""Haversine distance, ETA calculator, and cross-city delivery guardrail."""

from dataclasses import dataclass
import math

from app.core.config import get_settings
from app.core.normalization import DEFAULT_CITY_COORDS, normalize_city


@dataclass(frozen=True)
class DeliveryCheckResult:
    """Outcome of checking whether a restaurant can deliver to the user's location."""

    allowed: bool
    code: str
    reason: str
    distance_km: float
    eta_minutes: int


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


def evaluate_delivery_feasibility(
    *,
    restaurant_name: str,
    restaurant_city: str,
    rest_lat: float,
    rest_lng: float,
    delivery_city: str,
    user_lat: float,
    user_lng: float,
    max_prep_minutes: int = 0,
    max_distance_km: float | None = None,
) -> DeliveryCheckResult:
    """Block cross-city delivery and distances exceeding max_delivery_distance_km."""
    settings = get_settings()
    limit_km = max_distance_km if max_distance_km is not None else settings.max_delivery_distance_km
    eta_min, dist_km = calculate_eta_minutes(
        max_prep_minutes=max_prep_minutes,
        rest_lat=rest_lat,
        rest_lng=rest_lng,
        user_lat=user_lat,
        user_lng=user_lng,
    )
    norm_rest_city = normalize_city(restaurant_city) or restaurant_city.strip()
    norm_user_city = normalize_city(delivery_city) or delivery_city.strip()

    if norm_rest_city.lower() != norm_user_city.lower():
        return DeliveryCheckResult(
            allowed=False,
            code="CROSS_CITY_DELIVERY",
            reason=(
                f"Cannot deliver from '{restaurant_name}' ({norm_rest_city}) to {norm_user_city} "
                f"({dist_km} km away, ~{eta_min} min). Please choose a restaurant in {norm_user_city} or update your delivery address/city."
            ),
            distance_km=dist_km,
            eta_minutes=eta_min,
        )

    if dist_km > limit_km:
        return DeliveryCheckResult(
            allowed=False,
            code="DELIVERY_OUT_OF_RANGE",
            reason=(
                f"'{restaurant_name}' is {dist_km} km away (~{eta_min} min), exceeding the "
                f"{limit_km:.0f} km delivery radius."
            ),
            distance_km=dist_km,
            eta_minutes=eta_min,
        )

    return DeliveryCheckResult(
        allowed=True,
        code="OK",
        reason=f"Estimated delivery in {eta_min} min ({dist_km} km, speed {settings.delivery_speed_kmh} km/h).",
        distance_km=dist_km,
        eta_minutes=eta_min,
    )
