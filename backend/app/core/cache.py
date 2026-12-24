"""Thread-safe in-memory TTL cache for STATIC catalog data ONLY.

Hard safety invariant:
- Stores immutable snapshots of `restaurants`, `dishes`, and `dish_allergens`
  plus precompiled `HybridMenuRAG` indices per city.
- NEVER caches carts, orders, confirmations, conversations, users, or profiles.
- Callers ALWAYS apply live diet, allergen (incl. blank=UNKNOWN), IST open-hours,
  ETA, and budget rules on every request.
- Keyed weakly by SQLAlchemy `Engine` so pytest runs using distinct in-memory
  SQLite engines never leak cached data into one another.
"""

from __future__ import annotations

import threading
import time
import weakref
from collections import defaultdict
from dataclasses import dataclass
from typing import TYPE_CHECKING

from sqlalchemy import Engine, select
from sqlalchemy.orm import Session

from app.models.catalog import Dish, DishAllergen, Restaurant

if TYPE_CHECKING:
    from app.agents.menu_rag import HybridMenuRAG

DEFAULT_CATALOG_TTL_SECONDS = 300.0


@dataclass(frozen=True, slots=True)
class CachedRestaurant:
    id: str
    name: str
    city: str
    cuisine: str
    description: str
    lat: float
    lng: float
    rating: float
    open_hours: str
    open_start_min: int
    open_end_min: int
    is_open: bool
    price_band: int
    injection_flagged: bool


@dataclass(frozen=True, slots=True)
class CachedDish:
    id: str
    restaurant_id: str
    name: str
    veg_type: str
    jain_friendly: bool
    spice_level: int
    allergens_known: bool
    allergens_raw: str
    price: int
    prep_minutes: int
    rating: float


class CatalogSnapshot:
    """Immutable snapshot of catalog rows with lazily cached per-city RAG indices."""

    def __init__(
        self,
        restaurants: list[CachedRestaurant],
        dishes_by_rest: dict[str, list[CachedDish]],
        allergens_by_dish: dict[str, tuple[str, ...]],
    ) -> None:
        self.restaurants: tuple[CachedRestaurant, ...] = tuple(restaurants)
        self.restaurants_by_id: dict[str, CachedRestaurant] = {r.id: r for r in restaurants}
        by_city: dict[str, list[CachedRestaurant]] = defaultdict(list)
        for r in restaurants:
            by_city[r.city].append(r)
        self.restaurants_by_city: dict[str, tuple[CachedRestaurant, ...]] = {
            city: tuple(rows) for city, rows in by_city.items()
        }
        self.dishes_by_rest: dict[str, tuple[CachedDish, ...]] = {
            rid: tuple(rows) for rid, rows in dishes_by_rest.items()
        }
        self.dishes_by_id: dict[str, CachedDish] = {
            d.id: d for rows in dishes_by_rest.values() for d in rows
        }
        self.allergens_by_dish: dict[str, tuple[str, ...]] = allergens_by_dish
        self._rag_lock = threading.Lock()
        self._rag_by_city: dict[str, HybridMenuRAG] = {}

    def filter_restaurants(
        self,
        *,
        city: str | None = None,
        cuisine: str | None = None,
        search: str | None = None,
        max_price_band: int | None = None,
        min_rating: float | None = None,
        flag_open_only: bool = False,
    ) -> list[CachedRestaurant]:
        base = self.restaurants_by_city.get(city, ()) if city else self.restaurants
        cuisine_low = cuisine.lower() if cuisine else None
        search_low = search.lower() if search else None
        out: list[CachedRestaurant] = []
        for r in base:
            if flag_open_only and not r.is_open:
                continue
            if cuisine_low and cuisine_low not in r.cuisine.lower():
                continue
            if search_low and search_low not in r.name.lower():
                continue
            if max_price_band is not None and r.price_band > max_price_band:
                continue
            if min_rating is not None and r.rating < min_rating:
                continue
            out.append(r)
        return out

    def get_allergens(self, dish_id: str) -> list[str]:
        alg = self.allergens_by_dish.get(dish_id)
        return list(alg) if alg else []

    def get_rag_for_city(self, city: str) -> HybridMenuRAG:
        """Return precompiled HybridMenuRAG index for all restaurants in a city."""
        cached = self._rag_by_city.get(city)
        if cached is not None:
            return cached
        with self._rag_lock:
            cached = self._rag_by_city.get(city)
            if cached is not None:
                return cached
            from app.agents.menu_rag import HybridMenuRAG

            city_rests = list(self.restaurants_by_city.get(city, ()))
            city_dishes = {
                r.id: list(self.dishes_by_rest.get(r.id, ()))
                for r in city_rests
            }
            rag = HybridMenuRAG(city_rests, city_dishes)  # type: ignore[arg-type]
            self._rag_by_city[city] = rag
            return rag


_cache_lock = threading.Lock()
_engine_cache: weakref.WeakKeyDictionary[Engine, tuple[float, CatalogSnapshot]] = (
    weakref.WeakKeyDictionary()
)


def _load_snapshot_from_db(db: Session) -> CatalogSnapshot:
    rest_rows = db.scalars(
        select(Restaurant).order_by(Restaurant.rating.desc(), Restaurant.id.asc())
    ).all()
    restaurants = [
        CachedRestaurant(
            id=r.id,
            name=r.name,
            city=r.city,
            cuisine=r.cuisine,
            description=r.description,
            lat=r.lat,
            lng=r.lng,
            rating=r.rating,
            open_hours=r.open_hours,
            open_start_min=r.open_start_min,
            open_end_min=r.open_end_min,
            is_open=r.is_open,
            price_band=r.price_band,
            injection_flagged=r.injection_flagged,
        )
        for r in rest_rows
    ]

    dish_rows = db.scalars(select(Dish).order_by(Dish.id.asc())).all()
    dishes_by_rest: dict[str, list[CachedDish]] = defaultdict(list)
    for d in dish_rows:
        dishes_by_rest[d.restaurant_id].append(
            CachedDish(
                id=d.id,
                restaurant_id=d.restaurant_id,
                name=d.name,
                veg_type=d.veg_type,
                jain_friendly=d.jain_friendly,
                spice_level=d.spice_level,
                allergens_known=d.allergens_known,
                allergens_raw=d.allergens_raw,
                price=d.price,
                prep_minutes=d.prep_minutes,
                rating=d.rating,
            )
        )

    alg_rows = db.execute(select(DishAllergen.dish_id, DishAllergen.allergen)).all()
    alg_lists: dict[str, list[str]] = defaultdict(list)
    for did, token in alg_rows:
        alg_lists[did].append(token)
    allergens_by_dish = {did: tuple(sorted(tokens)) for did, tokens in alg_lists.items()}

    return CatalogSnapshot(restaurants, dishes_by_rest, allergens_by_dish)


def peek_catalog_snapshot(
    db: Session,
    *,
    ttl_seconds: float = DEFAULT_CATALOG_TTL_SECONDS,
) -> CatalogSnapshot | None:
    """Return cached static catalog snapshot if warm and unexpired, else None."""
    bind = db.get_bind()
    engine = bind.engine if hasattr(bind, "engine") else bind
    if isinstance(engine, Engine):
        entry = _engine_cache.get(engine)
        if entry is not None and (time.monotonic() - entry[0]) < ttl_seconds:
            return entry[1]
    return None


def get_catalog_snapshot(
    db: Session,
    *,
    ttl_seconds: float = DEFAULT_CATALOG_TTL_SECONDS,
) -> CatalogSnapshot:
    """Return cached static catalog snapshot for the session's engine, refreshing on expiry."""
    bind = db.get_bind()
    engine = bind.engine if hasattr(bind, "engine") else bind
    now = time.monotonic()

    if isinstance(engine, Engine):
        entry = _engine_cache.get(engine)
        if entry is not None and (now - entry[0]) < ttl_seconds:
            return entry[1]

    snap = _load_snapshot_from_db(db)
    # Never cache empty snapshots (e.g. before initial seed completes)
    if isinstance(engine, Engine) and snap.restaurants:
        with _cache_lock:
            _engine_cache[engine] = (now, snap)
    return snap


def clear_catalog_cache() -> None:
    """Invalidate all cached static catalog snapshots (e.g. after re-seeding)."""
    with _cache_lock:
        _engine_cache.clear()
