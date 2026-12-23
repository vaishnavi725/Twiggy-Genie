"""Canonical normalization for cities, allergens, diets, and default city centroids."""

from typing import Iterable

CANONICAL_ALLERGENS: frozenset[str] = frozenset(
    {"dairy", "egg", "gluten", "peanut", "shellfish", "soy", "tree_nut"}
)

CANONICAL_DIETS: tuple[str, ...] = ("veg", "jain", "eggetarian", "nonveg")

CANONICAL_CITIES: tuple[str, ...] = (
    "Bengaluru",
    "Mumbai",
    "Delhi",
    "Hyderabad",
    "Chennai",
    "Pune",
)

# Derived directly from dataset mean lat/lng per city (documented in Phase 1 blueprint)
DEFAULT_CITY_COORDS: dict[str, tuple[float, float]] = {
    "Bengaluru": (12.9680, 77.5871),
    "Chennai": (13.0689, 80.2747),
    "Delhi": (28.6225, 77.2146),
    "Hyderabad": (17.3892, 78.4804),
    "Mumbai": (19.0590, 72.8782),
    "Pune": (18.5116, 73.8745),
}

_CITY_ALIASES: dict[str, str] = {
    "bengaluru": "Bengaluru",
    "bangalore": "Bengaluru",
    "bengalooru": "Bengaluru",
    "blr": "Bengaluru",
    "mumbai": "Mumbai",
    "bombay": "Mumbai",
    "bom": "Mumbai",
    "delhi": "Delhi",
    "new delhi": "Delhi",
    "ncr": "Delhi",
    "del": "Delhi",
    "hyderabad": "Hyderabad",
    "hyd": "Hyderabad",
    "chennai": "Chennai",
    "madras": "Chennai",
    "chn": "Chennai",
    "pune": "Pune",
    "poona": "Pune",
    "pnq": "Pune",
}

_ALLERGEN_ALIASES: dict[str, str] = {
    # peanut
    "peanut": "peanut",
    "peanuts": "peanut",
    "groundnut": "peanut",
    "groundnuts": "peanut",
    "moongfali": "peanut",
    # tree_nut
    "tree_nut": "tree_nut",
    "tree nut": "tree_nut",
    "tree nuts": "tree_nut",
    "treenut": "tree_nut",
    "treenuts": "tree_nut",
    "nut": "tree_nut",
    "nuts": "tree_nut",
    "almond": "tree_nut",
    "almonds": "tree_nut",
    "cashew": "tree_nut",
    "cashews": "tree_nut",
    "walnut": "tree_nut",
    "walnuts": "tree_nut",
    "pistachio": "tree_nut",
    "pistachios": "tree_nut",
    "hazelnut": "tree_nut",
    # dairy
    "dairy": "dairy",
    "milk": "dairy",
    "lactose": "dairy",
    "cheese": "dairy",
    "butter": "dairy",
    "ghee": "dairy",
    "cream": "dairy",
    "curd": "dairy",
    "yogurt": "dairy",
    "paneer": "dairy",
    # egg
    "egg": "egg",
    "eggs": "egg",
    "egg_white": "egg",
    "egg yolk": "egg",
    # gluten
    "gluten": "gluten",
    "wheat": "gluten",
    "maida": "gluten",
    "barley": "gluten",
    "rye": "gluten",
    "bread": "gluten",
    # soy
    "soy": "soy",
    "soya": "soy",
    "soybean": "soy",
    "soybeans": "soy",
    "soy sauce": "soy",
    "soya sauce": "soy",
    "tofu": "soy",
    "edamame": "soy",
    # shellfish
    "shellfish": "shellfish",
    "prawn": "shellfish",
    "prawns": "shellfish",
    "shrimp": "shellfish",
    "crab": "shellfish",
    "lobster": "shellfish",
    "mussel": "shellfish",
    "mussels": "shellfish",
    "oyster": "shellfish",
    "oysters": "shellfish",
    "clam": "shellfish",
    "clams": "shellfish",
}

_DIET_ALIASES: dict[str, str] = {
    "veg": "veg",
    "vegetarian": "veg",
    "pure veg": "veg",
    "veggie": "veg",
    "jain": "jain",
    "jain-friendly": "jain",
    "jain friendly": "jain",
    "eggetarian": "eggetarian",
    "egg": "eggetarian",
    "eggitarian": "eggetarian",
    "nonveg": "nonveg",
    "non-veg": "nonveg",
    "non veg": "nonveg",
    "non-vegetarian": "nonveg",
    "non vegetarian": "nonveg",
    "all": "nonveg",
}


def normalize_city(city: str | None) -> str | None:
    """Map city aliases (e.g. 'Bangalore' -> 'Bengaluru'). Return stripped input if unknown."""
    if not city:
        return None
    cleaned = " ".join(city.strip().split())
    if not cleaned:
        return None
    return _CITY_ALIASES.get(cleaned.lower(), cleaned.title())


def normalize_allergen(token: str) -> str:
    """Map colloquial allergen strings (e.g. 'peanuts', 'milk', 'nuts') to canonical tokens."""
    cleaned = " ".join(token.strip().lower().replace("-", " ").split())
    if cleaned in _ALLERGEN_ALIASES:
        return _ALLERGEN_ALIASES[cleaned]
    underscored = cleaned.replace(" ", "_")
    if underscored in _ALLERGEN_ALIASES:
        return _ALLERGEN_ALIASES[underscored]
    return underscored


def normalize_allergens(tokens: Iterable[str] | None) -> list[str]:
    """Normalize, deduplicate, and sort allergen list."""
    if not tokens:
        return []
    seen: set[str] = set()
    result: list[str] = []
    for raw in tokens:
        if not raw or not raw.strip():
            continue
        norm = normalize_allergen(raw)
        if norm and norm not in seen:
            seen.add(norm)
            result.append(norm)
    return sorted(result)


def normalize_diet(diet: str | None) -> str:
    """Normalize diet label to one of veg, jain, eggetarian, nonveg."""
    if not diet:
        return "nonveg"
    cleaned = " ".join(diet.strip().lower().split())
    if cleaned in _DIET_ALIASES:
        return _DIET_ALIASES[cleaned]
    raise ValueError(
        f"Unsupported diet '{diet}'. Allowed values: {', '.join(CANONICAL_DIETS)}."
    )
