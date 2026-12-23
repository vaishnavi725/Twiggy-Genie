"""Genie Constraint Intelligence Engine: merges hard profile rules with request constraints."""

from dataclasses import dataclass

from app.agents.intent_parser import ExtractedConstraints
from app.core.normalization import normalize_allergens, normalize_city, normalize_diet

# Strictness rank: higher number = stricter diet
_DIET_STRICTNESS = {
    "nonveg": 0,
    "eggetarian": 1,
    "veg": 2,
    "jain": 3,
}


@dataclass(frozen=True)
class MergedConstraints:
    """Hard constraints ALWAYS take precedence over soft preferences."""

    # Hard constraints
    city: str
    diet: str
    allergens: list[str]
    max_budget: int | None
    max_delivery_minutes: int | None
    # Soft preferences
    cuisine: str | None
    dish_query: str | None
    restaurant_query: str | None
    spice_preference: str | None
    quantity: int
    wants_dessert: bool
    wants_light: bool


def merge_constraints(
    *,
    profile_city: str,
    profile_diet: str,
    profile_allergens: list[str],
    profile_budget: int | None,
    extracted: ExtractedConstraints,
    enforce_request_budget_only: bool = False,
) -> MergedConstraints:
    """Merge user profile (hard safety baseline) with request-level constraints.

    Safety rule: A request can make diet/allergens/budget STRICTER, never weaker than
    the user's stored safety profile! (e.g., a veg user's profile stays veg even if text
    doesn't repeat it; peanut allergy in profile is always enforced.)
    """
    p_diet = normalize_diet(profile_diet)
    if extracted.diet:
        r_diet = normalize_diet(extracted.diet)
        eff_diet = r_diet if _DIET_STRICTNESS[r_diet] >= _DIET_STRICTNESS[p_diet] else p_diet
    else:
        eff_diet = p_diet

    eff_allergens = normalize_allergens(list(profile_allergens or []) + list(extracted.allergens or []))
    eff_city = normalize_city(extracted.city) or normalize_city(profile_city) or "Bengaluru"

    # Budget: take stricter positive limit (request overrides only if stricter or profile unset)
    budgets = []
    if extracted.max_budget and extracted.max_budget > 0:
        budgets.append(extracted.max_budget)
    if not enforce_request_budget_only and profile_budget and profile_budget > 0:
        budgets.append(profile_budget)
    eff_budget = min(budgets) if budgets else None

    return MergedConstraints(
        city=eff_city,
        diet=eff_diet,
        allergens=eff_allergens,
        max_budget=eff_budget,
        max_delivery_minutes=extracted.max_delivery_minutes,
        cuisine=extracted.cuisine,
        dish_query=extracted.dish_query,
        restaurant_query=extracted.restaurant_query,
        spice_preference=extracted.spice_preference,
        quantity=max(1, extracted.quantity or 1),
        wants_dessert=extracted.wants_dessert,
        wants_light=extracted.wants_light,
    )
