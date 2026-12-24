"""Catalog service: restaurant discovery, open-hours & ETA enrichment, menu safety annotations."""

from collections import defaultdict

from sqlalchemy.orm import Session

from app.core.cache import CachedDish, CachedRestaurant, get_catalog_snapshot, peek_catalog_snapshot
from app.core.clock import Clock, SystemClock, is_restaurant_open_now
from app.core.exceptions import NotFoundError
from app.core.normalization import normalize_allergens, normalize_city, normalize_diet
from app.guardrails.allergen import evaluate_allergen_safety
from app.guardrails.diet import evaluate_diet_safety
from app.guardrails.injection import sanitize_untrusted_text
from app.models.catalog import Dish, Restaurant
from app.repositories.catalog_repo import CatalogRepository
from app.repositories.user_repo import UserRepository
from app.schemas.catalog import (
    DishOut,
    MenuResponse,
    RestaurantListResponse,
    RestaurantSummaryOut,
)
from app.services.eta_service import calculate_eta_minutes, resolve_user_location


class CatalogService:
    def __init__(self, db: Session, clock: Clock | None = None) -> None:
        self.db = db
        self.clock = clock or SystemClock()
        self.catalog = CatalogRepository(db)
        self.users = UserRepository(db)

    def _user_context(self, user_id: str | None) -> tuple[str, list[str], float, float, str]:
        """Return `(diet, allergens, lat, lng, city)` for user or neutral defaults."""
        if not user_id:
            lat, lng, _, _ = resolve_user_location(
                address_lat=None, address_lng=None, address_text=None, profile_city="Bengaluru"
            )
            return "nonveg", [], lat, lng, "Bengaluru"
        profile = self.users.get_profile(user_id)
        if not profile:
            lat, lng, _, _ = resolve_user_location(
                address_lat=None, address_lng=None, address_text=None, profile_city="Bengaluru"
            )
            return "nonveg", [], lat, lng, "Bengaluru"
        addr = self.users.get_default_address(user_id)
        lat, lng, _, _ = resolve_user_location(
            address_lat=addr.lat if addr else None,
            address_lng=addr.lng if addr else None,
            address_text=addr.line1 if addr else None,
            profile_city=profile.city,
        )
        return profile.diet, list(profile.allergens or []), lat, lng, profile.city

    def _to_restaurant_out(
        self,
        rest: Restaurant | CachedRestaurant,
        *,
        user_lat: float,
        user_lng: float,
        min_prep_minutes: int = 15,
        matching_safe_dishes: int | None = None,
    ) -> RestaurantSummaryOut:
        open_now, reason = is_restaurant_open_now(
            is_open_flag=rest.is_open,
            open_start_min=rest.open_start_min,
            open_end_min=rest.open_end_min,
            now_ist=self.clock.now_ist(),
        )
        eta, dist = calculate_eta_minutes(
            max_prep_minutes=min_prep_minutes,
            rest_lat=rest.lat,
            rest_lng=rest.lng,
            user_lat=user_lat,
            user_lng=user_lng,
        )
        return RestaurantSummaryOut(
            id=rest.id,
            name=rest.name,
            city=rest.city,
            cuisine=rest.cuisine,
            description=sanitize_untrusted_text(rest.description),
            lat=rest.lat,
            lng=rest.lng,
            rating=rest.rating,
            open_hours=rest.open_hours,
            is_open=rest.is_open,
            is_orderable_now=open_now,
            open_status_reason=reason,
            price_band=rest.price_band,
            distance_km=dist,
            eta_minutes=eta,
            matching_safe_dishes=matching_safe_dishes,
            injection_flagged=rest.injection_flagged,
        )

    def _dish_allowed(
        self,
        dish: Dish | CachedDish,
        dish_allergens: list[str],
        diet: str,
        allergens: list[str],
    ) -> tuple[bool, bool, bool, bool, str]:
        d_res = evaluate_diet_safety(
            dish_name=dish.name,
            veg_type=dish.veg_type,
            jain_friendly=dish.jain_friendly,
            user_diet=diet,
        )
        a_res = evaluate_allergen_safety(
            dish_name=dish.name,
            dish_allergens_known=dish.allergens_known,
            dish_allergens=dish_allergens,
            user_allergens=allergens,
        )
        allowed = d_res.allowed and a_res.allowed
        reasons = [r for r in (d_res.reason if not d_res.allowed else "", a_res.reason if not a_res.allowed else "") if r]
        if not reasons:
            reason = f"{d_res.reason} {a_res.reason}"
        else:
            reason = " ".join(reasons)
        return allowed, d_res.allowed, a_res.allowed, a_res.unknown_allergens, reason

    def search_restaurants(
        self,
        *,
        user_id: str | None = None,
        city: str | None = None,
        cuisine: str | None = None,
        search: str | None = None,
        diet: str | None = None,
        allergens: list[str] | None = None,
        max_price_band: int | None = None,
        min_rating: float | None = None,
        open_only: bool = False,
        max_eta_minutes: int | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> RestaurantListResponse:
        u_diet, u_allergens, u_lat, u_lng, u_city = self._user_context(user_id)
        eff_city = normalize_city(city) if city is not None else (u_city if user_id else None)
        eff_diet = normalize_diet(diet) if diet is not None else u_diet
        eff_allergens = normalize_allergens(allergens) if allergens is not None else u_allergens

        now_ist = self.clock.now_ist()
        snap = peek_catalog_snapshot(self.db)
        if snap is None and open_only:
            # Cold-cache fast path: skip loading dishes/allergens when zero restaurants are open now
            rest_rows = self.catalog.list_restaurants(
                city=eff_city,
                cuisine=cuisine,
                search=search,
                max_price_band=max_price_band,
                min_rating=min_rating,
                flag_open_only=True,
            )
            open_rows = [
                r
                for r in rest_rows
                if is_restaurant_open_now(
                    is_open_flag=r.is_open,
                    open_start_min=r.open_start_min,
                    open_end_min=r.open_end_min,
                    now_ist=now_ist,
                )[0]
            ]
            if not open_rows:
                return RestaurantListResponse(
                    items=[],
                    total=0,
                    page=page,
                    page_size=page_size,
                    has_more=False,
                )

        if snap is None:
            snap = get_catalog_snapshot(self.db)
        restaurants = snap.filter_restaurants(
            city=eff_city,
            cuisine=cuisine,
            search=search,
            max_price_band=max_price_band,
            min_rating=min_rating,
            flag_open_only=open_only,
        )
        # Filter IST open hours dynamically BEFORE scanning dishes (never cache open-hours state)
        if open_only:
            restaurants = [
                r
                for r in restaurants
                if is_restaurant_open_now(
                    is_open_flag=r.is_open,
                    open_start_min=r.open_start_min,
                    open_end_min=r.open_end_min,
                    now_ist=now_ist,
                )[0]
            ]
        if not restaurants:
            return RestaurantListResponse(
                items=[],
                total=0,
                page=page,
                page_size=page_size,
                has_more=False,
            )

        results: list[RestaurantSummaryOut] = []
        for rest in restaurants:
            dlist = snap.dishes_by_rest.get(rest.id, ())
            safe_dishes = [
                d
                for d in dlist
                if self._dish_allowed(d, snap.get_allergens(d.id), eff_diet, eff_allergens)[0]
            ]
            # If user explicitly asked for veg/jain/allergen-safe options, filter out restaurants with 0 safe dishes
            if (diet is not None or (allergens is not None and len(allergens) > 0)) and not safe_dishes:
                continue
            min_prep = min((d.prep_minutes for d in safe_dishes), default=15)
            out = self._to_restaurant_out(
                rest,
                user_lat=u_lat,
                user_lng=u_lng,
                min_prep_minutes=min_prep,
                matching_safe_dishes=len(safe_dishes),
            )
            if open_only and not out.is_orderable_now:
                continue
            if max_eta_minutes is not None and (out.eta_minutes or 999) > max_eta_minutes:
                continue
            results.append(out)

        total = len(results)
        start = (page - 1) * page_size
        end = start + page_size
        page_items = results[start:end]
        return RestaurantListResponse(
            items=page_items,
            total=total,
            page=page,
            page_size=page_size,
            has_more=end < total,
        )

    def get_restaurant_detail(
        self, restaurant_id: str, *, user_id: str | None = None
    ) -> RestaurantSummaryOut:
        snap = get_catalog_snapshot(self.db)
        rest = snap.restaurants_by_id.get(restaurant_id)
        if not rest:
            raise NotFoundError("Restaurant", restaurant_id)
        _, _, u_lat, u_lng, _ = self._user_context(user_id)
        dishes = snap.dishes_by_rest.get(rest.id, ())
        min_prep = min((d.prep_minutes for d in dishes), default=15)
        return self._to_restaurant_out(rest, user_lat=u_lat, user_lng=u_lng, min_prep_minutes=min_prep)

    def get_menu(
        self,
        restaurant_id: str,
        *,
        user_id: str | None = None,
        diet: str | None = None,
        allergens: list[str] | None = None,
        max_price: int | None = None,
        min_spice: int | None = None,
        max_spice: int | None = None,
        search: str | None = None,
        include_excluded: bool = False,
    ) -> MenuResponse:
        snap = get_catalog_snapshot(self.db)
        rest = snap.restaurants_by_id.get(restaurant_id)
        if not rest:
            raise NotFoundError("Restaurant", restaurant_id)
        u_diet, u_allergens, u_lat, u_lng, _ = self._user_context(user_id)
        eff_diet = normalize_diet(diet) if diet is not None else u_diet
        eff_allergens = normalize_allergens(allergens) if allergens is not None else u_allergens

        dishes = snap.dishes_by_rest.get(rest.id, ())

        # Detect duplicate names within restaurant (739 groups in dataset)
        ids_by_name: dict[str, list[str]] = defaultdict(list)
        for d in dishes:
            ids_by_name[d.name].append(d.id)

        out_dishes: list[DishOut] = []
        excluded_summary: list[dict] = []
        for d in dishes:
            if search and search.lower() not in d.name.lower():
                continue
            if max_price is not None and d.price > max_price:
                continue
            if min_spice is not None and d.spice_level < min_spice:
                continue
            if max_spice is not None and d.spice_level > max_spice:
                continue
            d_allergens = snap.get_allergens(d.id)
            allowed, diet_ok, alg_ok, unknown_alg, reason = self._dish_allowed(
                d, d_allergens, eff_diet, eff_allergens
            )
            dups = ids_by_name[d.name]
            dto = DishOut(
                id=d.id,
                restaurant_id=rest.id,
                restaurant_name=rest.name,
                name=d.name,
                veg_type=d.veg_type,
                jain_friendly=d.jain_friendly,
                spice_level=d.spice_level,
                allergens_known=d.allergens_known,
                allergens=d_allergens,
                price=d.price,
                prep_minutes=d.prep_minutes,
                rating=d.rating,
                allowed_for_user=allowed,
                safety_reason=reason,
                diet_ok=diet_ok,
                allergen_ok=alg_ok,
                unknown_allergens=unknown_alg,
                is_ambiguous_name=len(dups) > 1,
                duplicate_variant_ids=dups if len(dups) > 1 else [],
            )
            if allowed or include_excluded:
                out_dishes.append(dto)
            if not allowed:
                excluded_summary.append(
                    {"dish_id": d.id, "name": d.name, "reason": reason}
                )

        min_prep = min((d.prep_minutes for d in out_dishes if d.allowed_for_user), default=15)
        rest_out = self._to_restaurant_out(
            rest,
            user_lat=u_lat,
            user_lng=u_lng,
            min_prep_minutes=min_prep,
            matching_safe_dishes=sum(1 for d in out_dishes if d.allowed_for_user),
        )
        return MenuResponse(
            restaurant=rest_out,
            dishes=out_dishes,
            excluded_count=len(excluded_summary),
            excluded_summary=excluded_summary,
        )

    def get_dish_detail(self, dish_id: str, *, user_id: str | None = None) -> DishOut:
        snap = get_catalog_snapshot(self.db)
        dish = snap.dishes_by_id.get(dish_id)
        if not dish:
            raise NotFoundError("Dish", dish_id)
        rest = snap.restaurants_by_id.get(dish.restaurant_id)
        if not rest:
            raise NotFoundError("Restaurant", dish.restaurant_id)
        u_diet, u_allergens, _, _, _ = self._user_context(user_id)
        d_allergens = snap.get_allergens(dish.id)
        allowed, diet_ok, alg_ok, unknown_alg, reason = self._dish_allowed(
            dish, d_allergens, u_diet, u_allergens
        )
        siblings = [
            d.id for d in snap.dishes_by_rest.get(rest.id, ()) if d.name == dish.name
        ]
        return DishOut(
            id=dish.id,
            restaurant_id=rest.id,
            restaurant_name=rest.name,
            name=dish.name,
            veg_type=dish.veg_type,
            jain_friendly=dish.jain_friendly,
            spice_level=dish.spice_level,
            allergens_known=dish.allergens_known,
            allergens=d_allergens,
            price=dish.price,
            prep_minutes=dish.prep_minutes,
            rating=dish.rating,
            allowed_for_user=allowed,
            safety_reason=reason,
            diet_ok=diet_ok,
            allergen_ok=alg_ok,
            unknown_allergens=unknown_alg,
            is_ambiguous_name=len(siblings) > 1,
            duplicate_variant_ids=siblings if len(siblings) > 1 else [],
        )
