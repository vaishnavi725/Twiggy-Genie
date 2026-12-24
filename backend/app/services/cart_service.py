"""Cart service with hard backend diet, allergen, closed-restaurant, and version checks."""

from sqlalchemy.orm import Session

from app.core.cache import get_catalog_snapshot
from app.core.clock import Clock, SystemClock, is_restaurant_open_now
from app.core.config import get_settings
from app.core.exceptions import ConflictError, GuardrailViolationError, NotFoundError
from app.guardrails.allergen import evaluate_allergen_safety
from app.guardrails.budget import evaluate_budget
from app.guardrails.diet import evaluate_diet_safety
from app.models.commerce import CartItem
from app.repositories.cart_repo import CartRepository
from app.repositories.catalog_repo import CatalogRepository
from app.repositories.user_repo import UserRepository
from app.schemas.cart import CartItemOut, CartSummaryOut, SafeBasketCheck
from app.services.audit_service import AuditService
from app.services.eta_service import (
    evaluate_delivery_feasibility,
    resolve_user_location,
)


class CartService:
    def __init__(self, db: Session, clock: Clock | None = None) -> None:
        self.db = db
        self.clock = clock or SystemClock()
        self.carts = CartRepository(db)
        self.catalog = CatalogRepository(db)
        self.users = UserRepository(db)
        self.audit = AuditService(db)
        self.settings = get_settings()

    def _validate_dish_for_user(
        self, user_id: str, dish_id: str
    ) -> tuple:
        profile = self.users.get_profile(user_id)
        if not profile:
            raise NotFoundError("Profile", user_id)
        snap = get_catalog_snapshot(self.db)
        dish = snap.dishes_by_id.get(dish_id)
        if not dish:
            raise NotFoundError("Dish", dish_id)
        rest = snap.restaurants_by_id.get(dish.restaurant_id)
        if not rest:
            raise NotFoundError("Restaurant", dish.restaurant_id)

        open_now, open_reason = is_restaurant_open_now(
            is_open_flag=rest.is_open,
            open_start_min=rest.open_start_min,
            open_end_min=rest.open_end_min,
            now_ist=self.clock.now_ist(),
        )
        if not open_now:
            self.audit.record(
                user_id=user_id,
                event_type="cart_rejected_restaurant_closed",
                resource_type="dish",
                resource_id=dish.id,
                decision={"restaurant_id": rest.id, "reason": open_reason},
            )
            self.db.commit()
            raise GuardrailViolationError(
                "RESTAURANT_CLOSED",
                f"Cannot add '{dish.name}' from '{rest.name}': {open_reason}",
                details={"restaurant_id": rest.id, "dish_id": dish.id},
            )

        d_res = evaluate_diet_safety(
            dish_name=dish.name,
            veg_type=dish.veg_type,
            jain_friendly=dish.jain_friendly,
            user_diet=profile.diet,
        )
        if not d_res.allowed:
            self.audit.record(
                user_id=user_id,
                event_type="cart_rejected_diet",
                resource_type="dish",
                resource_id=dish.id,
                decision={"diet": profile.diet, "reason": d_res.reason},
            )
            self.db.commit()
            raise GuardrailViolationError(
                "DIET_VIOLATION",
                d_res.reason,
                details={"dish_id": dish.id, "user_diet": profile.diet},
            )

        dish_allergens = snap.get_allergens(dish.id)
        a_res = evaluate_allergen_safety(
            dish_name=dish.name,
            dish_allergens_known=dish.allergens_known,
            dish_allergens=dish_allergens,
            user_allergens=list(profile.allergens or []),
        )
        if not a_res.allowed:
            self.audit.record(
                user_id=user_id,
                event_type="cart_rejected_allergen",
                resource_type="dish",
                resource_id=dish.id,
                decision={
                    "user_allergens": profile.allergens,
                    "dish_allergens_known": dish.allergens_known,
                    "dish_allergens": dish_allergens,
                    "reason": a_res.reason,
                },
            )
            self.db.commit()
            raise GuardrailViolationError(
                "ALLERGEN_UNKNOWN" if a_res.unknown_allergens else "ALLERGEN_VIOLATION",
                a_res.reason,
                details={
                    "dish_id": dish.id,
                    "conflicts": list(a_res.conflicts),
                    "unknown_allergens": a_res.unknown_allergens,
                },
            )

        addr = self.users.get_default_address(user_id)
        delivery_city = addr.city if addr else profile.city
        u_lat, u_lng, _, _ = resolve_user_location(
            address_lat=addr.lat if addr else None,
            address_lng=addr.lng if addr else None,
            address_text=addr.line1 if addr else None,
            profile_city=delivery_city,
        )
        delivery_check = evaluate_delivery_feasibility(
            restaurant_name=rest.name,
            restaurant_city=rest.city,
            rest_lat=rest.lat,
            rest_lng=rest.lng,
            delivery_city=delivery_city,
            user_lat=u_lat,
            user_lng=u_lng,
            max_prep_minutes=dish.prep_minutes,
        )
        if not delivery_check.allowed:
            self.audit.record(
                user_id=user_id,
                event_type="cart_rejected_delivery_zone",
                resource_type="dish",
                resource_id=dish.id,
                decision={
                    "restaurant_city": rest.city,
                    "delivery_city": delivery_city,
                    "distance_km": delivery_check.distance_km,
                    "code": delivery_check.code,
                },
            )
            self.db.commit()
            raise GuardrailViolationError(
                delivery_check.code,
                delivery_check.reason,
                details={
                    "restaurant_city": rest.city,
                    "delivery_city": delivery_city,
                    "distance_km": delivery_check.distance_km,
                },
            )

        return profile, rest, dish, dish_allergens, d_res, a_res

    def add_item(
        self,
        user_id: str,
        *,
        dish_id: str,
        quantity: int = 1,
        replace_restaurant: bool = False,
    ) -> CartSummaryOut:
        if quantity < 1 or quantity > self.settings.max_item_quantity:
            raise GuardrailViolationError(
                "INVALID_QUANTITY",
                f"Quantity must be between 1 and {self.settings.max_item_quantity}.",
            )
        _, rest, dish, _, _, _ = self._validate_dish_for_user(user_id, dish_id)

        cart = self.carts.get_or_create_cart(user_id, for_update=True)
        existing_items = self.carts.get_items(cart.id)
        if cart.restaurant_id and cart.restaurant_id != rest.id and existing_items:
            if not replace_restaurant:
                current_rest = self.catalog.get_restaurant(cart.restaurant_id)
                current_name = current_rest.name if current_rest else "another restaurant"
                raise ConflictError(
                    "DIFFERENT_RESTAURANT",
                    f"Your cart already has items from {current_name}. Clear or replace your cart to order from {rest.name}.",
                    details={
                        "current_restaurant_id": cart.restaurant_id,
                        "current_restaurant_name": current_name,
                        "requested_restaurant_id": rest.id,
                        "requested_restaurant_name": rest.name,
                    },
                )
            self.carts.clear_items(cart)

        cart.restaurant_id = rest.id
        existing = self.carts.get_item_by_dish(cart.id, dish.id)
        if existing:
            new_qty = existing.quantity + quantity
            if new_qty > self.settings.max_item_quantity:
                raise GuardrailViolationError(
                    "INVALID_QUANTITY",
                    f"Total quantity for '{dish.name}' cannot exceed {self.settings.max_item_quantity}.",
                )
            existing.quantity = new_qty
        else:
            self.db.add(CartItem(cart_id=cart.id, dish_id=dish.id, quantity=quantity))

        cart.version += 1
        self.db.commit()
        return self.get_summary(user_id)

    def update_item(self, user_id: str, *, dish_id: str, quantity: int) -> CartSummaryOut:
        if quantity < 0 or quantity > self.settings.max_item_quantity:
            raise GuardrailViolationError(
                "INVALID_QUANTITY",
                f"Quantity must be between 0 and {self.settings.max_item_quantity}.",
            )
        cart = self.carts.get_or_create_cart(user_id, for_update=True)
        item = self.carts.get_item_by_dish(cart.id, dish_id)
        if not item:
            raise NotFoundError("Cart item", dish_id)
        if quantity == 0:
            self.db.delete(item)
        else:
            self._validate_dish_for_user(user_id, dish_id)
            item.quantity = quantity
        self.db.flush()
        remaining = self.carts.get_items(cart.id)
        if not remaining:
            cart.restaurant_id = None
        cart.version += 1
        self.db.commit()
        return self.get_summary(user_id)

    def remove_item(self, user_id: str, *, dish_id: str) -> CartSummaryOut:
        return self.update_item(user_id, dish_id=dish_id, quantity=0)

    def clear_cart(self, user_id: str) -> CartSummaryOut:
        cart = self.carts.get_or_create_cart(user_id, for_update=True)
        self.carts.clear_items(cart)
        self.db.commit()
        return self.get_summary(user_id)

    def get_summary(
        self,
        user_id: str,
        *,
        address_id: str | None = None,
        request_max_budget: int | None = None,
    ) -> CartSummaryOut:
        profile = self.users.get_profile(user_id)
        if not profile:
            raise NotFoundError("Profile", user_id)
        cart = self.carts.get_cart(user_id)
        if cart is None:
            cart = self.carts.get_or_create_cart(user_id)
            self.db.commit()  # persist only when creating a brand-new cart

        raw_items = self.carts.get_items(cart.id)
        if not raw_items or not cart.restaurant_id:
            return CartSummaryOut(
                cart_id=cart.id,
                version=cart.version,
                restaurant_id=None,
                restaurant_name=None,
                is_orderable_now=False,
                open_status_reason="Cart is empty.",
                items=[],
                item_count=0,
                subtotal=0,
                delivery_fee=0,
                total_amount=0,
                distance_km=None,
                eta_minutes=None,
                eta_source="none",
                all_checks_passed=False,
                high_value_required=False,
                safety_checks=[SafeBasketCheck(name="cart", passed=False, detail="Cart is empty.")],
            )

        snap = get_catalog_snapshot(self.db)
        rest = snap.restaurants_by_id.get(cart.restaurant_id)
        if not rest:
            raise NotFoundError("Restaurant", cart.restaurant_id)
        open_now, open_reason = is_restaurant_open_now(
            is_open_flag=rest.is_open,
            open_start_min=rest.open_start_min,
            open_end_min=rest.open_end_min,
            now_ist=self.clock.now_ist(),
        )

        addr = (
            self.users.get_address(user_id, address_id)
            if address_id
            else self.users.get_default_address(user_id)
        )
        delivery_city = addr.city if addr else profile.city
        u_lat, u_lng, _, eta_source = resolve_user_location(
            address_lat=addr.lat if addr else None,
            address_lng=addr.lng if addr else None,
            address_text=addr.line1 if addr else None,
            profile_city=delivery_city,
        )

        dish_ids = [ci.dish_id for ci in raw_items]
        dishes_map = {did: snap.dishes_by_id[did] for did in dish_ids if did in snap.dishes_by_id}
        allergen_map = {did: snap.get_allergens(did) for did in dish_ids}

        items_out: list[CartItemOut] = []
        subtotal = 0
        max_prep = 0
        all_diet_ok = True
        all_allergen_ok = True
        diet_issues: list[str] = []
        allergen_issues: list[str] = []

        for ci in raw_items:
            dish = dishes_map.get(ci.dish_id)
            if not dish:
                continue
            d_allergens = allergen_map.get(dish.id, [])
            d_res = evaluate_diet_safety(
                dish_name=dish.name,
                veg_type=dish.veg_type,
                jain_friendly=dish.jain_friendly,
                user_diet=profile.diet,
            )
            a_res = evaluate_allergen_safety(
                dish_name=dish.name,
                dish_allergens_known=dish.allergens_known,
                dish_allergens=d_allergens,
                user_allergens=list(profile.allergens or []),
            )
            if not d_res.allowed:
                all_diet_ok = False
                diet_issues.append(d_res.reason)
            if not a_res.allowed:
                all_allergen_ok = False
                allergen_issues.append(a_res.reason)

            line_total = dish.price * ci.quantity
            subtotal += line_total
            max_prep = max(max_prep, dish.prep_minutes)
            reason_text = f"{d_res.reason} {a_res.reason}"
            items_out.append(
                CartItemOut(
                    id=ci.id,
                    dish_id=dish.id,
                    name=dish.name,
                    veg_type=dish.veg_type,
                    jain_friendly=dish.jain_friendly,
                    spice_level=dish.spice_level,
                    allergens_known=dish.allergens_known,
                    allergens=d_allergens,
                    unit_price=dish.price,
                    quantity=ci.quantity,
                    line_total=line_total,
                    prep_minutes=dish.prep_minutes,
                    diet_ok=d_res.allowed,
                    allergen_ok=a_res.allowed,
                    safety_reason=reason_text,
                )
            )

        delivery_fee = self.settings.delivery_fee_inr
        total_amount = subtotal + delivery_fee
        delivery_check = evaluate_delivery_feasibility(
            restaurant_name=rest.name,
            restaurant_city=rest.city,
            rest_lat=rest.lat,
            rest_lng=rest.lng,
            delivery_city=delivery_city,
            user_lat=u_lat,
            user_lng=u_lng,
            max_prep_minutes=max_prep,
        )
        eta_min, dist_km = delivery_check.eta_minutes, delivery_check.distance_km
        budget_res = evaluate_budget(
            total_amount=total_amount,
            user_budget=profile.default_budget,
            request_max_budget=request_max_budget,
        )

        checks = [
            SafeBasketCheck(
                name="diet",
                passed=all_diet_ok,
                detail=f"All items satisfy '{profile.diet}' diet." if all_diet_ok else "; ".join(diet_issues),
            ),
            SafeBasketCheck(
                name="allergens",
                passed=all_allergen_ok,
                detail=(
                    f"No declared allergens ({', '.join(profile.allergens) or 'none'}) and no excluded unknown-allergen items."
                    if all_allergen_ok
                    else "; ".join(allergen_issues)
                ),
            ),
            SafeBasketCheck(
                name="budget",
                passed=budget_res.allowed,
                detail=budget_res.reason,
            ),
            SafeBasketCheck(
                name="availability",
                passed=open_now,
                detail=open_reason if not open_now else f"{rest.name} is open ({rest.open_hours} IST).",
            ),
            SafeBasketCheck(
                name="eta",
                passed=delivery_check.allowed,
                detail=delivery_check.reason,
            ),
        ]
        all_passed = all(c.passed for c in checks)

        return CartSummaryOut(
            cart_id=cart.id,
            version=cart.version,
            restaurant_id=rest.id,
            restaurant_name=rest.name,
            is_orderable_now=open_now,
            open_status_reason=open_reason,
            items=items_out,
            item_count=sum(i.quantity for i in items_out),
            subtotal=subtotal,
            delivery_fee=delivery_fee,
            total_amount=total_amount,
            distance_km=dist_km,
            eta_minutes=eta_min,
            eta_source=eta_source,
            all_checks_passed=all_passed,
            high_value_required=budget_res.high_value_required,
            safety_checks=checks,
        )
