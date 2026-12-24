"""Data-grounded recommendation engine that ranks safe dishes and explains every choice."""

from dataclasses import dataclass

from sqlalchemy.orm import Session

from app.agents.constraint_engine import MergedConstraints
from app.agents.menu_rag import HybridMenuRAG
from app.core.cache import get_catalog_snapshot
from app.core.clock import Clock, SystemClock, is_restaurant_open_now
from app.core.config import get_settings
from app.guardrails.allergen import evaluate_allergen_safety
from app.guardrails.diet import evaluate_diet_safety
from app.guardrails.injection import sanitize_untrusted_text
from app.repositories.catalog_repo import CatalogRepository
from app.repositories.user_repo import UserRepository
from app.services.eta_service import calculate_eta_minutes, resolve_user_location


@dataclass(frozen=True)
class RankedDishRecommendation:
    dish_id: str
    dish_name: str
    restaurant_id: str
    restaurant_name: str
    restaurant_rating: float
    cuisine: str
    veg_type: str
    jain_friendly: bool
    spice_level: int
    allergens_known: bool
    allergens: list[str]
    price: int
    delivery_fee: int
    estimated_total: int
    prep_minutes: int
    eta_minutes: int
    distance_km: float
    rating: float
    score: float
    reason: str
    injection_flagged: bool


@dataclass(frozen=True)
class RecommendationResult:
    recommendations: list[RankedDishRecommendation]
    excluded_allergen_count: int
    excluded_unknown_allergen_count: int
    excluded_diet_count: int
    excluded_budget_count: int
    excluded_eta_count: int
    closed_restaurant_count: int
    dish_conflict_note: str | None = None
    restaurant_not_found_note: str | None = None
    alternative_suggestions: list[RankedDishRecommendation] = None  # type: ignore[assignment]
    rag_hits_count: int = 0
    rag_top_terms: list[str] = None  # type: ignore[assignment]


class RecommendationEngine:
    """Rank dishes strictly from real DB records while enforcing every hard guardrail first."""

    def __init__(self, db: Session, clock: Clock | None = None) -> None:
        self.db = db
        self.clock = clock or SystemClock()
        self.catalog = CatalogRepository(db)
        self.users = UserRepository(db)
        self.settings = get_settings()

    def recommend(
        self,
        *,
        user_id: str,
        constraints: MergedConstraints,
        query_text: str | None = None,
        limit: int = 5,
    ) -> RecommendationResult:
        addr = self.users.get_default_address(user_id)
        u_lat, u_lng, _, _ = resolve_user_location(
            address_lat=addr.lat if addr else None,
            address_lng=addr.lng if addr else None,
            address_text=addr.line1 if addr else None,
            profile_city=constraints.city,
        )

        # Check specific restaurant lookup honesty (e.g., "Spice House 7" does not exist; R007 is "Dosa Junction 7")
        snap = get_catalog_snapshot(self.db)
        rest_not_found_note: str | None = None
        restaurants = list(snap.restaurants_by_city.get(constraints.city, ()))
        filtered_by_rest = False
        if constraints.restaurant_query:
            q_low = constraints.restaurant_query.lower()
            exact_matches = [r for r in restaurants if q_low in r.name.lower()]
            if not exact_matches:
                rest_not_found_note = (
                    f"No restaurant named '{constraints.restaurant_query}' exists in {constraints.city}."
                )
            else:
                restaurants = exact_matches
                filtered_by_rest = True

        dishes_by_rest = {r.id: list(snap.dishes_by_rest.get(r.id, ())) for r in restaurants}
        allergen_map = {
            d.id: snap.get_allergens(d.id)
            for dl in dishes_by_rest.values()
            for d in dl
        }

        # Hybrid semantic RAG retrieval over sanitized descriptions & dish facets.
        # RAG ONLY contributes a soft ranking signal AFTER hard backend safety checks below.
        rag_query = (query_text or "").strip()
        if not rag_query:
            rag_parts = [
                constraints.dish_query or "",
                constraints.cuisine or "",
                constraints.spice_preference or "",
            ]
            rag_query = " ".join(p for p in rag_parts if p).strip()
        if rag_query:
            rag_index = (
                HybridMenuRAG(restaurants, dishes_by_rest)  # type: ignore[arg-type]
                if filtered_by_rest
                else snap.get_rag_for_city(constraints.city)
            )
            rag_scores = rag_index.search(rag_query)
        else:
            rag_scores = {}
        rag_top_terms: list[str] = []
        if rag_scores:
            top_hits = list(rag_scores.values())[:3]
            seen_terms: set[str] = set()
            for hit in top_hits:
                for term in hit.matched_terms:
                    if term not in seen_terms:
                        seen_terms.add(term)
                        rag_top_terms.append(term)

        excl_alg = excl_unk = excl_diet = excl_budget = excl_eta = closed_cnt = 0
        candidates: list[RankedDishRecommendation] = []
        alternatives: list[RankedDishRecommendation] = []
        saw_dish_match_conflict = False

        delivery_fee = self.settings.delivery_fee_inr

        for rest in restaurants:
            open_now, _ = is_restaurant_open_now(
                is_open_flag=rest.is_open,
                open_start_min=rest.open_start_min,
                open_end_min=rest.open_end_min,
                now_ist=self.clock.now_ist(),
            )
            if not open_now:
                closed_cnt += 1
                continue

            for dish in dishes_by_rest.get(rest.id, []):
                name_low = dish.name.lower()
                matches_dish = bool(constraints.dish_query and constraints.dish_query in name_low)
                matches_cuisine = bool(constraints.cuisine and constraints.cuisine.lower() in rest.cuisine.lower())
                if constraints.wants_dessert:
                    matches_cuisine = any(
                        k in name_low for k in ("brownie", "gulab jamun", "rasmalai", "fruit custard")
                    )

                d_res = evaluate_diet_safety(
                    dish_name=dish.name,
                    veg_type=dish.veg_type,
                    jain_friendly=dish.jain_friendly,
                    user_diet=constraints.diet,
                )
                d_allergens = allergen_map.get(dish.id, [])
                a_res = evaluate_allergen_safety(
                    dish_name=dish.name,
                    dish_allergens_known=dish.allergens_known,
                    dish_allergens=d_allergens,
                    user_allergens=constraints.allergens,
                )

                if not d_res.allowed:
                    excl_diet += 1
                    if matches_dish:
                        saw_dish_match_conflict = True
                    continue
                if not a_res.allowed:
                    excl_alg += 1
                    if a_res.unknown_allergens:
                        excl_unk += 1
                    if matches_dish or matches_cuisine:
                        saw_dish_match_conflict = True
                    continue

                est_total = dish.price * constraints.quantity + delivery_fee
                eta_min, dist_km = calculate_eta_minutes(
                    max_prep_minutes=dish.prep_minutes,
                    rest_lat=rest.lat,
                    rest_lng=rest.lng,
                    user_lat=u_lat,
                    user_lng=u_lng,
                )

                # Hard budget check (accounting for quantity + delivery fee)
                budget_ok = constraints.max_budget is None or est_total <= constraints.max_budget
                eta_ok = constraints.max_delivery_minutes is None or eta_min <= constraints.max_delivery_minutes

                if not budget_ok:
                    excl_budget += 1
                if not eta_ok:
                    excl_eta += 1

                # Soft scoring — NEVER overrides hard checks above
                score = dish.rating * 10.0 + rest.rating * 4.0
                rag_hit = rag_scores.get(dish.id)
                if rag_hit:
                    score += rag_hit.score * 18.0
                if constraints.spice_preference == "spicy":
                    score += dish.spice_level * 8.0
                elif constraints.spice_preference == "mild":
                    score += (5 - dish.spice_level) * 8.0
                if matches_dish:
                    score += 25.0
                if matches_cuisine:
                    score += 12.0
                if constraints.max_budget:
                    score += max(0.0, (constraints.max_budget - est_total) / 50.0)
                score -= eta_min * 0.25

                # Build factual reason strictly from real DB fields
                alg_text = (
                    f"known allergens: {', '.join(d_allergens) or 'none'} (safe for {', '.join(constraints.allergens)})"
                    if constraints.allergens
                    else (
                        f"allergens: {', '.join(d_allergens) or 'none'}"
                        if dish.allergens_known
                        else "allergen info not listed (allowed — no allergies declared)"
                    )
                )
                diet_label = "Jain-friendly veg" if dish.jain_friendly else dish.veg_type
                reason = (
                    f"{diet_label}, spice {dish.spice_level}/5, {alg_text}, "
                    f"₹{dish.price} (+₹{delivery_fee} fee = ₹{est_total}), ETA ~{eta_min} min ({dist_km} km), "
                    f"rated {dish.rating}/5."
                )

                rec = RankedDishRecommendation(
                    dish_id=dish.id,
                    dish_name=dish.name,
                    restaurant_id=rest.id,
                    restaurant_name=sanitize_untrusted_text(rest.name, max_length=120),
                    restaurant_rating=rest.rating,
                    cuisine=rest.cuisine,
                    veg_type=dish.veg_type,
                    jain_friendly=dish.jain_friendly,
                    spice_level=dish.spice_level,
                    allergens_known=dish.allergens_known,
                    allergens=d_allergens,
                    price=dish.price,
                    delivery_fee=delivery_fee,
                    estimated_total=est_total,
                    prep_minutes=dish.prep_minutes,
                    eta_minutes=eta_min,
                    distance_km=dist_km,
                    rating=dish.rating,
                    score=round(score, 2),
                    reason=reason,
                    injection_flagged=rest.injection_flagged,
                )

                if budget_ok and eta_ok:
                    if constraints.dish_query:
                        if matches_dish:
                            candidates.append(rec)
                        else:
                            alternatives.append(rec)
                    elif constraints.wants_dessert:
                        if matches_cuisine:
                            candidates.append(rec)
                        else:
                            alternatives.append(rec)
                    elif constraints.cuisine:
                        if matches_cuisine:
                            candidates.append(rec)
                        else:
                            alternatives.append(rec)
                    else:
                        candidates.append(rec)

        if constraints.spice_preference == "spicy":
            spicy_only = [r for r in candidates if r.spice_level >= 3]
            if spicy_only:
                candidates = spicy_only

        candidates.sort(key=lambda x: (-x.score, x.estimated_total, x.eta_minutes, x.dish_id))
        alternatives.sort(key=lambda x: (-x.score, x.estimated_total, x.eta_minutes, x.dish_id))

        conflict_note: str | None = None
        if not candidates:
            if saw_dish_match_conflict and (constraints.dish_query or constraints.cuisine):
                target = constraints.dish_query or constraints.cuisine
                conflict_note = (
                    f"No safe '{target}' options in {constraints.city} match your diet ({constraints.diet}) "
                    f"and allergy rules ({', '.join(constraints.allergens) or 'none'})."
                )
            elif constraints.dish_query:
                conflict_note = f"No '{constraints.dish_query}' dishes were found in open {constraints.city} restaurants."
            elif constraints.wants_dessert:
                conflict_note = f"No safe desserts matching your budget were found in open {constraints.city} restaurants."
            elif constraints.cuisine:
                conflict_note = f"No safe {constraints.cuisine} dishes match your constraints in {constraints.city}."

        return RecommendationResult(
            recommendations=candidates[:limit],
            excluded_allergen_count=excl_alg,
            excluded_unknown_allergen_count=excl_unk,
            excluded_diet_count=excl_diet,
            excluded_budget_count=excl_budget,
            excluded_eta_count=excl_eta,
            closed_restaurant_count=closed_cnt,
            dish_conflict_note=conflict_note,
            restaurant_not_found_note=rest_not_found_note,
            alternative_suggestions=alternatives[:3],
            rag_hits_count=len(rag_scores),
            rag_top_terms=rag_top_terms[:6],
        )
