"""Time-of-day (IST) & weather-aware safe dish suggestions.

Hard safety rules (diet, allergens with blank=UNKNOWN, budget) ALWAYS run.
Time-of-day and weather act strictly as soft ranking cues.
"""

from __future__ import annotations

import math
import re
import threading
import time
from typing import Any

import httpx
from sqlalchemy.orm import Session

from app.core.cache import get_catalog_snapshot
from app.core.clock import Clock, SystemClock, is_restaurant_open_now
from app.core.config import get_settings
from app.core.exceptions import NotFoundError
from app.core.normalization import DEFAULT_CITY_COORDS, normalize_city
from app.guardrails.allergen import evaluate_allergen_safety
from app.guardrails.diet import evaluate_diet_safety
from app.repositories.user_repo import UserRepository
from app.services.eta_service import haversine_km, resolve_user_location

WEATHER_CACHE_TTL_SECONDS = 900.0  # 15 minutes
WEATHER_FAILURE_TTL_SECONDS = 60.0  # negative-cache failures to prevent 2.5s stalls
_weather_lock = threading.Lock()
_weather_cache: dict[str, tuple[float, float, str | None, float | None, str]] = {}

VALID_WEATHER = frozenset({"rainy", "hot", "cold", "clear"})


def resolve_daypart(hour_ist: int) -> dict[str, Any]:
    """Map IST hour (0-23) to meal slot, headline, and preferred cuisines/spice."""
    if 5 <= hour_ist < 11:
        return {
            "id": "breakfast",
            "label": "Morning Breakfast",
            "cuisines": ("South Indian", "Healthy"),
            "prefer_mild": True,
            "headline": "Start light & fresh this morning",
        }
    if 11 <= hour_ist < 16:
        return {
            "id": "lunch",
            "label": "Midday Lunch",
            "cuisines": ("Biryani", "North Indian", "Healthy", "South Indian"),
            "prefer_mild": False,
            "headline": "Balanced midday picks for lunch",
        }
    if 16 <= hour_ist < 19:
        return {
            "id": "snacks",
            "label": "Evening Snacks",
            "cuisines": ("Street Food", "Chinese", "Desserts"),
            "prefer_mild": False,
            "headline": "Crispy evening bites & sweet treats",
        }
    if 19 <= hour_ist < 23:
        return {
            "id": "dinner",
            "label": "Dinner Cravings",
            "cuisines": ("North Indian", "Biryani", "Seafood", "Chinese"),
            "prefer_mild": False,
            "headline": "Hearty dinner favorites tonight",
        }
    return {
        "id": "late_night",
        "label": "Late-Night Bites",
        "cuisines": ("Street Food", "Biryani", "Chinese", "Desserts"),
        "prefer_mild": False,
        "headline": "Late-night cravings from open kitchens",
    }


def _map_wmo_weather(code: int, temp_c: float | None) -> str:
    if code in (51, 53, 55, 56, 57, 61, 63, 65, 66, 67, 80, 81, 82, 95, 96, 99):
        return "rainy"
    if temp_c is not None and temp_c >= 32.0:
        return "hot"
    if temp_c is not None and temp_c <= 20.0:
        return "cold"
    return "clear"


def fetch_city_weather(city: str) -> tuple[str | None, float | None, str]:
    """Fetch current weather from Open-Meteo (free, no API key) with 15-min cache and clean fallback."""
    canon = normalize_city(city) or "Bengaluru"
    coords = DEFAULT_CITY_COORDS.get(canon)
    if not coords:
        return None, None, "unavailable"
    lat, lng = coords

    now = time.monotonic()
    with _weather_lock:
        cached = _weather_cache.get(canon)
        if cached and (now - cached[0]) < cached[1]:
            return cached[2], cached[3], cached[4]

    try:
        resp = httpx.get(
            "https://api.open-meteo.com/v1/forecast",
            params={
                "latitude": lat,
                "longitude": lng,
                "current": "temperature_2m,weather_code",
                "timezone": "Asia/Kolkata",
            },
            timeout=2.5,
        )
        resp.raise_for_status()
        cur = resp.json().get("current") or {}
        temp_raw = cur.get("temperature_2m")
        code_raw = cur.get("weather_code")
        temp_c = float(temp_raw) if temp_raw is not None else None
        code = int(code_raw) if code_raw is not None else 0
        cond = _map_wmo_weather(code, temp_c)
        with _weather_lock:
            _weather_cache[canon] = (now, WEATHER_CACHE_TTL_SECONDS, cond, temp_c, "open_meteo")
        return cond, temp_c, "open_meteo"
    except Exception:
        with _weather_lock:
            _weather_cache[canon] = (now, WEATHER_FAILURE_TTL_SECONDS, None, None, "unavailable")
        return None, None, "unavailable"


def _weather_boost_config(condition: str | None) -> tuple[tuple[str, ...], str | None, str]:
    if condition == "rainy":
        return ("Street Food", "Chinese", "North Indian"), "spicy", "Rainy weather — hot & spicy comfort picks"
    if condition == "hot":
        return ("Healthy", "South Indian", "Desserts"), "mild", "Warm weather — light & cooling picks"
    if condition == "cold":
        return ("North Indian", "Biryani", "Chinese"), "spicy", "Cool weather — warm & hearty picks"
    return (), None, ""


class SuggestionsService:
    def __init__(self, db: Session, clock: Clock | None = None) -> None:
        self.db = db
        self.clock = clock or SystemClock()
        self.users = UserRepository(db)
        self.settings = get_settings()

    def get_suggestions(
        self,
        user_id: str,
        *,
        city: str | None = None,
        weather: str | None = None,
        limit: int = 6,
        fetch_live_weather: bool = True,
    ) -> dict[str, Any]:
        profile = self.users.get_profile(user_id)
        if not profile:
            raise NotFoundError("Profile", user_id)

        eff_city = normalize_city(city or profile.city) or "Bengaluru"
        now_ist = self.clock.now_ist()
        daypart = resolve_daypart(now_ist.hour)

        requested_weather = (weather or "auto").strip().lower()
        temp_c: float | None = None
        if requested_weather in VALID_WEATHER:
            eff_weather: str | None = requested_weather
            weather_source = "user_selected"
        elif fetch_live_weather:
            eff_weather, temp_c, weather_source = fetch_city_weather(eff_city)
        else:
            eff_weather, weather_source = None, "unavailable"

        w_cuisines, w_spice, w_note = _weather_boost_config(eff_weather)
        headline = w_note or daypart["headline"]
        reason_parts = [f"{daypart['label']} ({now_ist.strftime('%H:%M')} IST)"]
        if eff_weather:
            temp_txt = f" {temp_c:.1f}°C" if temp_c is not None else ""
            reason_parts.append(f"Weather: {eff_weather}{temp_txt}")
        reason_parts.append(f"Filtered strictly for {profile.diet} diet")
        if profile.allergens:
            reason_parts.append(f"no {', '.join(profile.allergens)} (UNKNOWN excluded)")

        snap = get_catalog_snapshot(self.db)
        addr = self.users.get_default_address(user_id)
        # Only use saved address coordinates if the address is in the requested city;
        # otherwise fall back to the requested city's centroid so ETAs are accurate.
        addr_in_city = bool(addr and normalize_city(addr.city) == eff_city)
        u_lat, u_lng, _, _ = resolve_user_location(
            address_lat=addr.lat if addr_in_city and addr else None,
            address_lng=addr.lng if addr_in_city and addr else None,
            address_text=addr.line1 if addr_in_city and addr else None,
            profile_city=eff_city,
        )

        delivery_fee = self.settings.delivery_fee_inr
        speed = self.settings.delivery_speed_kmh
        budget = profile.default_budget
        city_rests = [r for r in snap.restaurants if r.city == eff_city]

        open_count = 0
        scored: list[tuple[float, dict[str, Any]]] = []
        used_restaurants: set[str] = set()

        for rest in city_rests:
            is_open_now, _ = is_restaurant_open_now(
                is_open_flag=rest.is_open,
                open_start_min=rest.open_start_min,
                open_end_min=rest.open_end_min,
                now_ist=now_ist,
            )
            if is_open_now:
                open_count += 1
            elif not rest.is_open:
                # Permanently closed restaurants are never suggested
                continue

            dist_km = haversine_km(rest.lat, rest.lng, u_lat, u_lng)
            travel_minutes = (dist_km / speed) * 60.0 if speed > 0 else 0.0
            for dish in snap.dishes_by_rest.get(rest.id, ()):
                d_res = evaluate_diet_safety(
                    dish_name=dish.name,
                    veg_type=dish.veg_type,
                    jain_friendly=dish.jain_friendly,
                    user_diet=profile.diet,
                )
                if not d_res.allowed:
                    continue
                d_algs = snap.get_allergens(dish.id)
                a_res = evaluate_allergen_safety(
                    dish_name=dish.name,
                    dish_allergens_known=dish.allergens_known,
                    dish_allergens=d_algs,
                    user_allergens=list(profile.allergens or []),
                )
                if not a_res.allowed:
                    continue
                if budget and (dish.price + delivery_fee) > budget:
                    continue

                score = float(dish.rating) * 10.0 + float(rest.rating) * 3.0
                why_bits: list[str] = []
                if is_open_now:
                    score += 50.0
                if rest.cuisine in daypart["cuisines"]:
                    score += 12.0
                    why_bits.append(f"great for {daypart['label'].lower()}")
                if w_cuisines and rest.cuisine in w_cuisines:
                    score += 15.0
                    why_bits.append(f"suits {eff_weather} weather")
                if w_spice == "spicy" and dish.spice_level >= 2:
                    score += 8.0
                    why_bits.append("warm & spicy")
                elif (w_spice == "mild" or daypart["prefer_mild"]) and dish.spice_level <= 2:
                    score += 8.0
                    why_bits.append("light & mild")

                why = ", ".join(why_bits[:2]) or f"top-rated {rest.cuisine}"
                dish_eta = max(1, int(math.ceil(dish.prep_minutes + travel_minutes)))
                scored.append(
                    (
                        score,
                        {
                            "dish_id": dish.id,
                            "dish_name": dish.name,
                            "restaurant_id": rest.id,
                            "restaurant_name": rest.name,
                            "cuisine": rest.cuisine,
                            "veg_type": dish.veg_type,
                            "jain_friendly": dish.jain_friendly,
                            "spice_level": dish.spice_level,
                            "price": dish.price,
                            "estimated_total": dish.price + delivery_fee,
                            "rating": dish.rating,
                            "eta_minutes": dish_eta,
                            "is_orderable_now": is_open_now,
                            "why": why.capitalize(),
                        },
                    )
                )

        scored.sort(key=lambda pair: (-pair[0], pair[1]["price"]))
        picks: list[dict[str, Any]] = []
        used_base_names: set[str] = set()
        for _, item in scored:
            if item["restaurant_id"] in used_restaurants:
                continue
            base_name = re.sub(r"\s*\([^)]*\)\s*", "", item["dish_name"]).strip().lower()
            if base_name in used_base_names:
                continue
            used_restaurants.add(item["restaurant_id"])
            used_base_names.add(base_name)
            picks.append(item)
            if len(picks) >= limit:
                break

        return {
            "city": eff_city,
            "ist_time": now_ist.strftime("%H:%M"),
            "daypart": daypart["id"],
            "daypart_label": daypart["label"],
            "weather_condition": eff_weather,
            "temperature_c": temp_c,
            "weather_source": weather_source,
            "headline": headline,
            "reason": " • ".join(reason_parts),
            "is_after_hours": open_count == 0,
            "suggestions": picks,
        }
