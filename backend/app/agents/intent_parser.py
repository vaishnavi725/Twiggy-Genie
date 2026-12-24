"""Structured intent and constraint extraction from natural-language user requests."""

import re
from dataclasses import dataclass, field

from app.agents.multilingual import MultilingualSignals, extract_multilingual_signals
from app.core.normalization import (
    CANONICAL_CITIES,
    normalize_allergens,
    normalize_city,
)

# Synonym mapping for extracting structured constraints cleanly and deterministically
_CUISINE_KEYWORDS: dict[str, str] = {
    "south indian": "South Indian",
    "dosa": "South Indian",
    "idli": "South Indian",
    "upma": "South Indian",
    "vada": "South Indian",
    "north indian": "North Indian",
    "paneer": "North Indian",
    "paratha": "North Indian",
    "dal": "North Indian",
    "chinese": "Chinese",
    "noodles": "Chinese",
    "fried rice": "Chinese",
    "manchurian": "Chinese",
    "schezwan": "Chinese",
    "biryani": "Biryani",
    "seafood": "Seafood",
    "prawn": "Seafood",
    "fish": "Seafood",
    "crab": "Seafood",
    "street food": "Street Food",
    "chaat": "Street Food",
    "pav": "Street Food",
    "bhel": "Street Food",
    "pani puri": "Street Food",
    "healthy": "Healthy",
    "salad": "Healthy",
    "quinoa": "Healthy",
    "khichdi": "Healthy",
    "dessert": "Desserts",
    "sweet": "Desserts",
    "brownie": "Desserts",
    "gulab jamun": "Desserts",
    "rasmalai": "Desserts",
    "custard": "Desserts",
}

_ALLERGEN_TRIGGERS: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"\b(?:no|without|avoid|free\s+of|allergic\s+to|allergy\s+to)\s+(?:any\s+)?(peanuts?|groundnuts?)\b", re.I), "peanut"),
    (re.compile(r"\b(?:peanut|groundnut)[-\s]?free\b", re.I), "peanut"),
    (re.compile(r"\b(?:no|without|avoid|free\s+of|allergic\s+to|allergy\s+to)\s+(?:any\s+)?(tree\s*nuts?|nuts?|almonds?|cashews?|walnuts?|pistachios?)\b", re.I), "tree_nut"),
    (re.compile(r"\b(?:nut|tree\s*nut)[-\s]?free\b", re.I), "tree_nut"),
    (re.compile(r"\b(?:no|without|avoid|free\s+of|allergic\s+to|allergy\s+to)\s+(?:any\s+)?(dairy|milk|lactose|cheese|butter|ghee|cream|curd)\b", re.I), "dairy"),
    (re.compile(r"\b(?:dairy|lactose|milk)[-\s]?free\b", re.I), "dairy"),
    (re.compile(r"\b(?:no|without|avoid|free\s+of|allergic\s+to|allergy\s+to)\s+(?:any\s+)?(gluten|wheat|maida)\b", re.I), "gluten"),
    (re.compile(r"\b(?:gluten|wheat)[-\s]?free\b", re.I), "gluten"),
    (re.compile(r"\b(?:no|without|avoid|free\s+of|allergic\s+to|allergy\s+to)\s+(?:any\s+)?(soy|soya|soy\s*sauce|tofu)\b", re.I), "soy"),
    (re.compile(r"\b(?:soy|soya)[-\s]?free\b", re.I), "soy"),
    (re.compile(r"\b(?:no|without|avoid|free\s+of|allergic\s+to|allergy\s+to)\s+(?:any\s+)?(eggs?)\b", re.I), "egg"),
    (re.compile(r"\begg[-\s]?free\b", re.I), "egg"),
    (re.compile(r"\b(?:no|without|avoid|free\s+of|allergic\s+to|allergy\s+to)\s+(?:any\s+)?(shellfish|prawns?|shrimp|crab|lobster)\b", re.I), "shellfish"),
    (re.compile(r"\bshellfish[-\s]?free\b", re.I), "shellfish"),
]

_WORD_NUMS = {
    "one": 1, "a": 1, "an": 1, "two": 2, "double": 2, "pair": 2,
    "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7,
    "eight": 8, "nine": 9, "ten": 10,
}

_CONFIRM_YES_PAT = re.compile(
    r"^\s*(yes|yep|yeah|confirm|confirmed|go ahead|place (?:the )?order|proceed|do it|sure|ok(?:ay)?,?\s*(?:place|confirm|go ahead))\b",
    re.I,
)
_CONFIRM_NO_PAT = re.compile(r"^\s*(no|nope|don't|do not|stop|abort|never\s*mind|cancel that)\b", re.I)


@dataclass
class ExtractedConstraints:
    """Structured constraints parsed from a user request."""

    intent: str = "discover"  # discover | order_dish | add_from_list | confirm_replace_cart | your_usual | checkout | cart_view | cart_modify | cart_remove | track_order | cancel_order | confirm_yes | confirm_no | clarify
    diet: str | None = None
    allergens: list[str] = field(default_factory=list)
    city: str | None = None
    cuisine: str | None = None
    dish_query: str | None = None
    restaurant_query: str | None = None
    max_budget: int | None = None
    max_delivery_minutes: int | None = None
    spice_preference: str | None = None  # mild | medium | spicy
    quantity: int | None = None
    wants_dessert: bool = False
    wants_light: bool = False
    is_ambiguous: bool = False
    ambiguous_safety: bool = False
    language: str = "en"
    replace_action: bool = False
    replace_target: str | None = None
    selected_ordinal: int | None = None
    confirm_replace_cart: bool = False
    remove_last: bool = False
    order_id_hint: str | None = None

    def to_compact_dict(self) -> dict:
        out: dict = {}
        if self.diet:
            out["diet"] = self.diet
        if self.allergens:
            out["allergens"] = self.allergens
        if self.city:
            out["city"] = self.city
        if self.cuisine:
            out["cuisine"] = self.cuisine
        if self.dish_query:
            out["dish_query"] = self.dish_query
        if self.restaurant_query:
            out["restaurant_query"] = self.restaurant_query
        if self.max_budget is not None:
            out["max_budget"] = self.max_budget
        if self.max_delivery_minutes is not None:
            out["max_delivery_minutes"] = self.max_delivery_minutes
        if self.spice_preference:
            out["spice_preference"] = self.spice_preference
        if self.quantity is not None:
            out["quantity"] = self.quantity
        return out


_CITY_TERMS: tuple[str, ...] = tuple(
    list(CANONICAL_CITIES) + ["bangalore", "bombay", "new delhi", "madras", "poona"]
)


def _extract_quantity(text: str, restaurant_query: str | None = None) -> int | None:
    low = text.lower()
    if restaurant_query:
        low = re.sub(re.escape(restaurant_query.lower()), " ", low)
    if re.search(r"\bfor\s+two\b|\bmake\s+it\s+two\b|\btwo\s+of\b|\bdouble\s+it\b", low):
        return 2
    m = re.search(r"\b(\d{1,2})\s+(?:x\s*)?(?:orders?\s+of\s+)?([a-z][a-z\s]{2,})", low)
    if m:
        num = int(m.group(1))
        tail = m.group(2)
        if not re.match(
            r"^(min|mins|minutes?|rupees?|inr|rs|km|in|at|from|on|to|near|with|without|"
            r"and|or|for|by|of|under|below|above|over|follow|ignore|please|if|the|a|an|"
            r"my|their|is|was|are|pm|am|hrs?|hours?)\b",
            tail,
        ):
            return num
    m2 = re.search(r"\bmake\s+it\s+(one|two|three|four|five|six|seven|eight|nine|ten|\d{1,2})\b", low)
    if m2:
        raw = m2.group(1)
        return int(raw) if raw.isdigit() else _WORD_NUMS.get(raw)
    return None


def _extract_dish_query(text: str) -> str | None:
    known_dishes = [
        "paneer biryani", "hyderabadi chicken biryani", "chicken biryani",
        "mutton biryani", "egg biryani", "veg dum biryani", "biryani",
        "prawn curry", "crab masala", "fish fry", "butter chicken",
        "chettinad chicken", "chicken kathi roll", "egg fried rice",
        "schezwan fried rice", "veg hakka noodles", "veg manchurian",
        "chilli paneer", "kung pao chicken", "mysore masala dosa",
        "masala dosa", "idli sambar", "medu vada", "rava upma",
        "aloo paratha", "chole bhature", "dal makhani", "kadai paneer",
        "paneer butter masala", "paneer tikka salad", "quinoa salad",
        "millet khichdi", "sprouts chaat", "bhel puri", "pani puri",
        "pav bhaji", "vada pav", "dabeli", "peanut chikki",
        "chocolate brownie", "gulab jamun", "rasmalai", "fruit custard",
        "lemon rice", "jeera rice", "rogan josh", "grilled chicken bowl",
        "veg thali",
    ]
    low = text.lower()
    for dish in known_dishes:
        if dish in low:
            return dish
    return None


def parse_request_constraints(
    text: str,
    *,
    has_active_cart: bool = False,
    explicit_lang: str | None = None,
) -> ExtractedConstraints:
    """Deterministically extract hard & soft constraints from user text in any supported language.

    Always safe to run without LLM calls; if a diet or allergy restriction is ambiguous,
    sets `ambiguous_safety=True` so Genie asks instead of guessing.
    """
    cleaned = " ".join(text.strip().split())
    low = cleaned.lower()
    ml: MultilingualSignals = extract_multilingual_signals(cleaned, explicit_lang=explicit_lang)
    c = ExtractedConstraints(language=ml.language)

    # Ambiguous diet/allergy check ALWAYS asks before searching or mutating cart
    if ml.ambiguous_safety:
        c.intent = "clarify"
        c.is_ambiguous = True
        c.ambiguous_safety = True
        return c

    # Language-specific intent overrides (e.g. "हाँ", "ऑर्डर रद्द करो", "कार्ट दिखाओ")
    if ml.intent_override:
        c.intent = ml.intent_override
        if ml.intent_override == "cart_remove":
            c.remove_last = True
        if ml.intent_override in ("track_order", "cancel_order"):
            m = re.search(r"([0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})", low)
            if m:
                c.order_id_hint = m.group(1)
        return c

    # "Your usual" / reorder past favorite (always re-validates safety & asks confirmation!)
    if re.search(r"\b(?:my|the|your)\s+usual\b|\breorder\s+(?:my\s+)?(?:usual|last|favorite|favourite)\b|\bsame\s+as\s+last\s+time\b", low):
        c.intent = "your_usual"
        return c

    # Explicit cart-replace confirmation (checked BEFORE generic confirm_yes)
    if re.search(r"\b(?:yes[,!\s]+)?(?:replace|switch|overwrite)\s+(?:my\s+|the\s+)?cart\b|\byes[,!\s]+replace\s+it\b", low):
        c.intent = "confirm_replace_cart"
        c.confirm_replace_cart = True
        return c

    # Ordinal selection from the last shown list (e.g. "add the first one", "pick #2", "add option 1")
    _ORD_MAP = {"first": 1, "1st": 1, "one": 1, "second": 2, "2nd": 2, "third": 3, "3rd": 3, "fourth": 4, "4th": 4, "fifth": 5, "5th": 5, "last": -1}
    m_ord = re.search(
        r"\b(?:add|pick|choose|take|select|get|order)\s+(?:the\s+)?(?:(first|1st|second|2nd|third|3rd|fourth|4th|fifth|5th|last)\s+(?:one|option|item|dish)|(?:#|option\s+|number\s+|no\.?\s*)([1-5]))\b",
        low,
    )
    if m_ord:
        raw_ord = m_ord.group(1) or m_ord.group(2)
        c.intent = "add_from_list"
        c.selected_ordinal = int(raw_ord) if raw_ord.isdigit() else _ORD_MAP[raw_ord]
        c.quantity = _extract_quantity(low) or 1
        return c

    # Confirmation responses (English)
    if _CONFIRM_YES_PAT.search(low) and len(low.split()) <= 8:
        c.intent = "confirm_yes"
        return c
    if _CONFIRM_NO_PAT.search(low) and len(low.split()) <= 6 and "no " not in low[3:]:
        c.intent = "confirm_no"
        return c

    # Cart / order management intents
    if re.search(r"\b(show|view|check|what(?:'s| is) in)\s+(my\s+)?cart\b|\bbasket\b", low):
        c.intent = "cart_view"
        return c
    if re.search(
        r"\b(?:checkout|check\s*out|proceed\s+to\s+checkout|preview\s+(?:my\s+)?order|review\s+(?:my\s+)?order|ready\s+to\s+checkout)\b",
        low,
    ) and len(low.split()) <= 6:
        c.intent = "checkout"
        return c
    if re.search(r"\bremove\s+(the\s+)?last(\s+item)?\b|\bdelete\s+(the\s+)?last\b", low):
        c.intent = "cart_remove"
        c.remove_last = True
        return c
    if re.search(r"\b(track|status|where(?:'s| is))\s+(my\s+)?order\b", low):
        c.intent = "track_order"
        m = re.search(r"([0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})", low)
        if m:
            c.order_id_hint = m.group(1)
        return c
    if re.search(r"\bcancel\s+(my\s+)?order\b", low):
        c.intent = "cancel_order"
        m = re.search(r"([0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})", low)
        if m:
            c.order_id_hint = m.group(1)
        return c

    # Replace / swap item intent (extract target dish X cleanly!)
    m_swap = re.search(
        r"\b(?:replace|swap)\s+(?:the\s+|my\s+)?(.+?)\s+(?:for|with|to)\s+(.+)$",
        low,
    )
    if m_swap:
        c.intent = "cart_modify"
        c.replace_action = True
        raw_target = re.sub(r"\b(?:item|dish|one|please)\b", "", m_swap.group(1)).strip(" ,.")
        c.replace_target = raw_target or None
    elif re.search(r"\b(replace|swap)\b", low):
        c.intent = "cart_modify"
        c.replace_action = True

    # Diet extraction (hard) — merge English + multilingual signals
    if re.search(r"\bjain\b", low):
        c.diet = "jain"
    elif re.search(r"\bnon[-\s]?veg(etarian)?\b", low):
        c.diet = "nonveg"
    elif re.search(r"\beggetarian|eggitarian\b", low):
        c.diet = "eggetarian"
    elif re.search(r"\bvegetarian|\bveg\b|\bpure\s+veg\b", low):
        c.diet = "veg"
    elif ml.diet:
        c.diet = ml.diet

    # Allergens (hard) — merge English + multilingual signals
    found_alg: list[str] = list(ml.allergens)
    for pat, token in _ALLERGEN_TRIGGERS:
        if pat.search(low):
            found_alg.append(token)
    c.allergens = normalize_allergens(found_alg)

    # Budget (hard)
    m_budget = re.search(r"(?:under|below|less\s+than|max|budget|within|upto|up\s+to)\s*(?:₹|rs\.?|inr)?\s*(\d{2,6})\b", low)
    if m_budget:
        c.max_budget = int(m_budget.group(1))
    else:
        m_inr = re.search(r"(?:₹|rs\.?)\s*(\d{2,6})\b", low)
        if m_inr:
            c.max_budget = int(m_inr.group(1))
        elif ml.max_budget is not None:
            c.max_budget = ml.max_budget

    # ETA (hard)
    m_eta = re.search(r"(?:within|in|under)\s*(\d{1,3})\s*(?:min|mins|minutes?)\b", low)
    if m_eta:
        c.max_delivery_minutes = int(m_eta.group(1))
    elif ml.max_delivery_minutes is not None:
        c.max_delivery_minutes = ml.max_delivery_minutes

    # Spice preference (soft)
    if re.search(r"\bless\s+spicy|\bmilder|\bmild|\blight\b|\bnot\s+(?:as\s+)?spicy|\blower\s+spice|\bno\s+spice\b", low):
        c.spice_preference = "mild"
        c.wants_light = "light" in low
    elif re.search(r"\bvery\s+spicy|\bextra\s+spicy|\bspicy|\bhot\b|\bmasaledar\b", low):
        c.spice_preference = "spicy"
    elif re.search(r"\bmedium\s+spice|\bmoderate\b", low):
        c.spice_preference = "medium"
    elif ml.spice_preference:
        c.spice_preference = ml.spice_preference

    # City mentions
    for city in _CITY_TERMS:
        if re.search(rf"\b{re.escape(city.lower())}\b", low):
            c.city = normalize_city(city)
            break

    # Restaurant mention: e.g. "order from Spice House 7, ..." or "order from Dosa House 41 in Pune, ..."
    m_rest = re.search(r"\bfrom\s+([A-Za-z][A-Za-z0-9\s&'-]{2,40}?)(?:,|\.|whatever|$)", cleaned, re.I)
    if m_rest:
        raw_rest = m_rest.group(1).strip()
        city_pat = "|".join(re.escape(ct) for ct in _CITY_TERMS)
        raw_rest = re.sub(rf"\s+(?:in|at|near)\s+(?:{city_pat})\s*$", "", raw_rest, flags=re.I).strip()
        c.restaurant_query = raw_rest

    # Cuisine & dessert detection
    for kw, cuisine in _CUISINE_KEYWORDS.items():
        if re.search(rf"\b{re.escape(kw)}\b", low):
            c.cuisine = cuisine
            if cuisine == "Desserts":
                c.wants_dessert = True
            break

    c.dish_query = _extract_dish_query(low)
    c.quantity = _extract_quantity(low, restaurant_query=c.restaurant_query)

    # Ambiguous / underspecified requests
    if re.fullmatch(r"(make it (two|2|three|3|double)|double it|same again|one more)\.?", low):
        if has_active_cart:
            c.intent = "cart_modify"
            return c
        c.intent = "clarify"
        c.is_ambiguous = True
        return c

    vague_patterns = (
        r"^(hi|hello|hey|help|something nice|surprise me|anything|food|hungry|order food|what do you have)\??\.?$",
    )
    if any(re.fullmatch(p, low) for p in vague_patterns):
        c.intent = "clarify"
        c.is_ambiguous = True
        return c

    if c.replace_action:
        c.intent = "cart_modify"
    elif c.dish_query or c.restaurant_query:
        c.intent = "order_dish"
    elif c.diet or c.cuisine or c.allergens or c.max_budget or c.max_delivery_minutes or c.spice_preference:
        c.intent = "discover"
    elif len(low.split()) <= 3:
        c.intent = "clarify"
        c.is_ambiguous = True

    return c
