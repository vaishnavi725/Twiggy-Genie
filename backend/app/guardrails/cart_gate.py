"""Mandatory code-based safety gate executed before every cart mutation.

This gate is completely deterministic (no LLM calls, no RAG overrides).
Even if an upstream planner, RAG retriever, or prompt injection suggests a dish,
every cart change MUST pass `CartSafetyGate` before mutating the user's cart.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from sqlalchemy.orm import Session

from app.core.clock import Clock, SystemClock, is_restaurant_open_now
from app.guardrails.allergen import evaluate_allergen_safety
from app.guardrails.diet import evaluate_diet_safety
from app.guardrails.injection import detect_injection
from app.repositories.catalog_repo import CatalogRepository
from app.repositories.user_repo import UserRepository
from app.services.eta_service import evaluate_delivery_feasibility, resolve_user_location


@dataclass(frozen=True)
class GateCheck:
    name: str
    passed: bool
    detail: str


@dataclass(frozen=True)
class CartGateResult:
    allowed: bool
    dish_id: str
    restaurant_id: str | None = None
    dish_name: str | None = None
    checks: list[GateCheck] = field(default_factory=list)
    blocking_reasons: list[str] = field(default_factory=list)
    injection_flagged: bool = False

    def summary(self) -> str:
        if self.allowed:
            flags = " (sanitized catalog text)" if self.injection_flagged else ""
            return f"PASSED all {len(self.checks)} code checks{flags}."
        return "BLOCKED: " + "; ".join(self.blocking_reasons)


class CartSafetyGate:
    """Deterministic pre-cart safety verifier backed solely by live DB state."""

    def __init__(self, db: Session, clock: Clock | None = None) -> None:
        self.db = db
        self.clock = clock or SystemClock()
        self.catalog = CatalogRepository(db)
        self.users = UserRepository(db)

    def check_dish_change(
        self,
        *,
        user_id: str,
        dish_id: str,
        quantity: int,
    ) -> CartGateResult:
        """Verify quantity, restaurant open hours (IST), diet, allergens, and injection hygiene."""
        checks: list[GateCheck] = []
        blocks: list[str] = []

        # 1. Quantity bounds
        qty_ok = 1 <= quantity <= 50
        checks.append(
            GateCheck(
                "quantity",
                qty_ok,
                f"Requested quantity {quantity} within [1, 50]." if qty_ok else f"Quantity {quantity} out of bounds [1, 50].",
            )
        )
        if not qty_ok:
            blocks.append(f"Quantity {quantity} must be between 1 and 50.")

        # 2. Dish & restaurant existence
        dish = self.catalog.get_dish(dish_id.strip().upper())
        if not dish:
            checks.append(GateCheck("catalog_lookup", False, f"Dish {dish_id} not found."))
            return CartGateResult(
                allowed=False,
                dish_id=dish_id,
                checks=checks,
                blocking_reasons=[f"Dish {dish_id} does not exist."],
            )
        rest = self.catalog.get_restaurant(dish.restaurant_id)
        if not rest:
            checks.append(GateCheck("catalog_lookup", False, "Parent restaurant not found."))
            return CartGateResult(
                allowed=False,
                dish_id=dish.id,
                dish_name=dish.name,
                checks=checks,
                blocking_reasons=["Parent restaurant does not exist."],
            )
        checks.append(GateCheck("catalog_lookup", True, f"Verified dish in {rest.name}."))

        # 3. Open hours & is_open check (injectable IST clock)
        open_now, open_reason = is_restaurant_open_now(
            is_open_flag=rest.is_open,
            open_start_min=rest.open_start_min,
            open_end_min=rest.open_end_min,
            now_ist=self.clock.now_ist(),
        )
        checks.append(GateCheck("availability", open_now, open_reason))
        if not open_now:
            blocks.append(open_reason)

        # 4. User profile lookup (never trust LLM-supplied weakened diet/allergens)
        profile = self.users.get_profile(user_id)
        user_diet = profile.diet if profile else "nonveg"
        user_allergens = list(profile.allergens) if profile else []

        # 5. Strict diet rule
        diet_res = evaluate_diet_safety(
            dish_name=dish.name,
            veg_type=dish.veg_type,
            jain_friendly=dish.jain_friendly,
            user_diet=user_diet,
        )
        checks.append(GateCheck("diet", diet_res.allowed, diet_res.reason))
        if not diet_res.allowed:
            blocks.append(diet_res.reason)

        # 6. Allergen rule (blank allergens = UNKNOWN -> blocked for allergic users)
        dish_allergens = self.catalog.get_allergens_map([dish.id]).get(dish.id, [])
        alg_res = evaluate_allergen_safety(
            dish_name=dish.name,
            dish_allergens_known=dish.allergens_known,
            dish_allergens=dish_allergens,
            user_allergens=user_allergens,
        )
        checks.append(GateCheck("allergens", alg_res.allowed, alg_res.reason))
        if not alg_res.allowed:
            blocks.append(alg_res.reason)

        # 6b. Cross-city / delivery radius feasibility check
        if profile is not None:
            addr = self.users.get_default_address(user_id)
            delivery_city = addr.city if addr else profile.city
            u_lat, u_lng, _, _ = resolve_user_location(
                address_lat=addr.lat if addr else None,
                address_lng=addr.lng if addr else None,
                address_text=addr.line1 if addr else None,
                profile_city=delivery_city,
            )
            del_res = evaluate_delivery_feasibility(
                restaurant_name=rest.name,
                restaurant_city=rest.city,
                rest_lat=rest.lat,
                rest_lng=rest.lng,
                delivery_city=delivery_city,
                user_lat=u_lat,
                user_lng=u_lng,
                max_prep_minutes=dish.prep_minutes,
            )
            checks.append(GateCheck("delivery", del_res.allowed, del_res.reason))
            if not del_res.allowed:
                blocks.append(del_res.reason)

        # 7. Prompt-injection hygiene check (does NOT block safe food, flags untrusted text)
        flagged = bool(rest.injection_flagged or detect_injection(f"{rest.name} {rest.description} {dish.name}"))
        checks.append(
            GateCheck(
                "injection_hygiene",
                True,
                "Catalog text sanitized (embedded instructions ignored)." if flagged else "No injection patterns detected.",
            )
        )

        return CartGateResult(
            allowed=not blocks,
            dish_id=dish.id,
            restaurant_id=rest.id,
            dish_name=dish.name,
            checks=checks,
            blocking_reasons=blocks,
            injection_flagged=flagged,
        )
