"""Two-phase order service with atomic row-locked confirmation consumption and lifecycle checks."""

from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from app.core.clock import Clock, SystemClock, is_restaurant_open_now
from app.core.config import get_settings
from app.core.order_events import order_event_hub
from app.core.exceptions import (
    ConflictError,
    ForbiddenError,
    GuardrailViolationError,
    NotFoundError,
)
from app.core.security import generate_confirmation_token
from app.guardrails.allergen import evaluate_allergen_safety
from app.guardrails.budget import evaluate_budget
from app.guardrails.diet import evaluate_diet_safety
from app.guardrails.order import can_cancel, can_transition
from app.models.commerce import Order, OrderConfirmation, OrderItem
from app.repositories.cart_repo import CartRepository
from app.repositories.catalog_repo import CatalogRepository
from app.repositories.order_repo import OrderRepository
from app.repositories.user_repo import UserRepository
from app.schemas.order import (
    OrderItemOut,
    OrderOut,
    OrderPreviewResponse,
    OrderStatusHistoryOut,
)
from app.services.audit_service import AuditService
from app.services.cart_service import CartService
from app.services.eta_service import (
    evaluate_delivery_feasibility,
    resolve_user_location,
)


class OrderService:
    def __init__(self, db: Session, clock: Clock | None = None) -> None:
        self.db = db
        self.clock = clock or SystemClock()
        self.orders = OrderRepository(db)
        self.carts = CartRepository(db)
        self.catalog = CatalogRepository(db)
        self.users = UserRepository(db)
        self.cart_service = CartService(db, clock=self.clock)
        self.audit = AuditService(db)
        self.settings = get_settings()

    def _serialize_order(self, order: Order) -> OrderOut:
        rest = self.catalog.get_restaurant(order.restaurant_id)
        items = self.orders.get_order_items(order.id)
        history = self.orders.get_status_history(order.id)
        return OrderOut(
            id=order.id,
            user_id=order.user_id,
            restaurant_id=order.restaurant_id,
            restaurant_name=rest.name if rest else order.restaurant_id,
            status=order.status,
            subtotal=order.subtotal,
            delivery_fee=order.delivery_fee,
            total_amount=order.total_amount,
            eta_minutes=order.eta_minutes,
            delivery_address_text=order.delivery_address_text,
            delivery_lat=order.delivery_lat,
            delivery_lng=order.delivery_lng,
            items=[
                OrderItemOut(
                    dish_id=i.dish_id,
                    name=i.dish_name_snapshot,
                    unit_price=i.unit_price_snapshot,
                    quantity=i.quantity,
                    line_total=i.line_total,
                )
                for i in items
            ],
            status_history=[
                OrderStatusHistoryOut(
                    from_status=h.from_status,
                    to_status=h.to_status,
                    actor=h.actor,
                    note=h.note,
                    created_at=h.created_at,
                )
                for h in history
            ],
            created_at=order.created_at,
            updated_at=order.updated_at,
        )

    def preview_order(
        self,
        user_id: str,
        *,
        address_id: str | None = None,
        request_max_budget: int | None = None,
    ) -> OrderPreviewResponse:
        summary = self.cart_service.get_summary(
            user_id, address_id=address_id, request_max_budget=request_max_budget
        )
        if not summary.items or not summary.restaurant_id or not summary.restaurant_name:
            raise GuardrailViolationError("EMPTY_CART", "Your cart is empty. Add items before previewing.")

        if not summary.all_checks_passed:
            failed = [c.detail for c in summary.safety_checks if not c.passed]
            raise GuardrailViolationError(
                "PREVIEW_VALIDATION_FAILED",
                "Order cannot be previewed until safety checks pass: " + " | ".join(failed),
                details={"checks": [c.model_dump() for c in summary.safety_checks]},
            )

        profile = self.users.get_profile(user_id)
        if not profile:
            raise NotFoundError("Profile", user_id)
        addr = None
        if address_id:
            addr = self.users.get_address(user_id, address_id)
            if not addr:
                raise NotFoundError("Address", address_id)
        else:
            addr = self.users.get_default_address(user_id)

        _, _, addr_text, eta_source = resolve_user_location(
            address_lat=addr.lat if addr else None,
            address_lng=addr.lng if addr else None,
            address_text=addr.line1 if addr else None,
            profile_city=profile.city,
        )

        token = generate_confirmation_token()
        expires_at = datetime.now(timezone.utc) + timedelta(
            seconds=self.settings.confirmation_ttl_seconds
        )
        conf = OrderConfirmation(
            token=token,
            user_id=user_id,
            cart_id=summary.cart_id,
            cart_version=summary.version,
            restaurant_id=summary.restaurant_id,
            address_id=addr.id if addr else None,
            subtotal=summary.subtotal,
            delivery_fee=summary.delivery_fee,
            total_amount=summary.total_amount,
            eta_minutes=summary.eta_minutes or 0,
            safety_snapshot={
                "checks": [c.model_dump() for c in summary.safety_checks],
                "request_max_budget": request_max_budget,
            },
            high_value_required=summary.high_value_required,
            expires_at=expires_at,
        )
        self.orders.create_confirmation(conf)
        self.audit.record(
            user_id=user_id,
            event_type="order_preview_created",
            resource_type="order_confirmation",
            resource_id=conf.id,
            decision={
                "cart_version": summary.version,
                "total_amount": summary.total_amount,
                "high_value_required": summary.high_value_required,
                "expires_at": expires_at.isoformat(),
            },
        )
        self.db.commit()

        hv_msg = (
            f"This order total (₹{summary.total_amount}) exceeds ₹{self.settings.high_value_threshold_inr}. "
            "An extra explicit confirmation (high_value_confirmed=true) is required to place it."
            if summary.high_value_required
            else None
        )
        return OrderPreviewResponse(
            confirmation_id=token,
            expires_at=expires_at,
            cart_version=summary.version,
            restaurant_id=summary.restaurant_id,
            restaurant_name=summary.restaurant_name,
            items=[i.model_dump() for i in summary.items],
            subtotal=summary.subtotal,
            delivery_fee=summary.delivery_fee,
            total_amount=summary.total_amount,
            eta_minutes=summary.eta_minutes or 0,
            distance_km=summary.distance_km or 0.0,
            eta_source=eta_source,
            delivery_address_text=addr_text,
            high_value_required=summary.high_value_required,
            high_value_message=hv_msg,
            all_checks_passed=True,
            safety_checks=summary.safety_checks,
        )

    def place_order(
        self,
        user_id: str,
        *,
        confirmation_id: str,
        high_value_confirmed: bool = False,
        idempotency_key: str | None = None,
    ) -> OrderOut:
        # Idempotency short-circuit for safe client retries
        if idempotency_key:
            existing = self.orders.get_order_by_idempotency_key(user_id, idempotency_key)
            if existing:
                return self._serialize_order(existing)

        conf = self.orders.get_confirmation_by_token(confirmation_id, for_update=True)
        if not conf:
            raise GuardrailViolationError(
                "INVALID_CONFIRMATION",
                "Invalid confirmation ID. Please call preview_order first.",
            )
        if conf.user_id != user_id:
            self.audit.record(
                user_id=user_id,
                event_type="order_cross_user_confirmation_attempt",
                resource_type="order_confirmation",
                resource_id=conf.id,
            )
            self.db.commit()
            raise ForbiddenError("Confirmation ID does not belong to the authenticated user.")
        if conf.used_at is not None:
            raise ConflictError(
                "CONFIRMATION_ALREADY_USED",
                "This confirmation ID has already been used. Please create a new preview_order.",
            )

        now_utc = datetime.now(timezone.utc)
        expires_at = conf.expires_at
        if expires_at.tzinfo is None:
            expires_at = expires_at.replace(tzinfo=timezone.utc)
        if expires_at < now_utc:
            raise GuardrailViolationError(
                "CONFIRMATION_EXPIRED",
                "This confirmation ID has expired. Please call preview_order again.",
            )

        if conf.high_value_required and not high_value_confirmed:
            raise GuardrailViolationError(
                "HIGH_VALUE_CONFIRMATION_REQUIRED",
                f"Order total ₹{conf.total_amount} exceeds ₹{self.settings.high_value_threshold_inr}. "
                "Please explicitly confirm high_value_confirmed=true.",
            )

        cart = self.carts.get_or_create_cart(user_id, for_update=True)
        if cart.id != conf.cart_id or cart.version != conf.cart_version:
            raise ConflictError(
                "CART_CHANGED",
                "Your cart changed after preview_order. Please call preview_order again.",
                details={"preview_cart_version": conf.cart_version, "current_cart_version": cart.version},
            )

        items = self.carts.get_items(cart.id)
        if not items or not cart.restaurant_id:
            raise GuardrailViolationError("EMPTY_CART", "Cart is empty.")

        # FULL RE-VALIDATION AT PLACEMENT TIME
        profile = self.users.get_profile(user_id)
        if not profile:
            raise NotFoundError("Profile", user_id)
        rest = self.catalog.get_restaurant(cart.restaurant_id)
        if not rest:
            raise NotFoundError("Restaurant", cart.restaurant_id)

        open_now, open_reason = is_restaurant_open_now(
            is_open_flag=rest.is_open,
            open_start_min=rest.open_start_min,
            open_end_min=rest.open_end_min,
            now_ist=self.clock.now_ist(),
        )
        if not open_now:
            raise GuardrailViolationError(
                "RESTAURANT_CLOSED",
                f"Order blocked because '{rest.name}' is now closed: {open_reason}",
            )

        allergen_map = self.catalog.get_allergens_map([i.dish_id for i in items])
        subtotal = 0
        max_prep = 0
        order_item_rows: list[OrderItem] = []
        for ci in items:
            dish = self.catalog.get_dish(ci.dish_id)
            if not dish:
                raise NotFoundError("Dish", ci.dish_id)
            d_res = evaluate_diet_safety(
                dish_name=dish.name,
                veg_type=dish.veg_type,
                jain_friendly=dish.jain_friendly,
                user_diet=profile.diet,
            )
            if not d_res.allowed:
                raise GuardrailViolationError("DIET_VIOLATION", d_res.reason)
            a_res = evaluate_allergen_safety(
                dish_name=dish.name,
                dish_allergens_known=dish.allergens_known,
                dish_allergens=allergen_map.get(dish.id, []),
                user_allergens=list(profile.allergens or []),
            )
            if not a_res.allowed:
                raise GuardrailViolationError("ALLERGEN_VIOLATION", a_res.reason)
            line_total = dish.price * ci.quantity
            subtotal += line_total
            max_prep = max(max_prep, dish.prep_minutes)
            order_item_rows.append(
                OrderItem(
                    dish_id=dish.id,
                    dish_name_snapshot=dish.name,
                    unit_price_snapshot=dish.price,
                    quantity=ci.quantity,
                    line_total=line_total,
                )
            )

        delivery_fee = self.settings.delivery_fee_inr
        total_amount = subtotal + delivery_fee
        req_max_budget = (conf.safety_snapshot or {}).get("request_max_budget")
        budget_res = evaluate_budget(
            total_amount=total_amount,
            user_budget=profile.default_budget,
            request_max_budget=req_max_budget,
        )
        if not budget_res.allowed:
            raise GuardrailViolationError("BUDGET_EXCEEDED", budget_res.reason)

        addr = self.users.get_address(user_id, conf.address_id) if conf.address_id else self.users.get_default_address(user_id)
        delivery_city = addr.city if addr else profile.city
        u_lat, u_lng, addr_text, _ = resolve_user_location(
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
            max_prep_minutes=max_prep,
        )
        if not delivery_check.allowed:
            raise GuardrailViolationError(delivery_check.code, delivery_check.reason)
        eta_min = delivery_check.eta_minutes

        # Atomically consume confirmation and create order
        conf.used_at = now_utc
        order = Order(
            user_id=user_id,
            restaurant_id=rest.id,
            confirmation_id=conf.id,
            idempotency_key=idempotency_key,
            status="PLACED",
            subtotal=subtotal,
            delivery_fee=delivery_fee,
            total_amount=total_amount,
            eta_minutes=eta_min,
            delivery_lat=u_lat,
            delivery_lng=u_lng,
            delivery_address_text=addr_text,
        )
        self.db.add(order)
        self.db.flush()
        for row in order_item_rows:
            row.order_id = order.id
            self.db.add(row)
        self.orders.add_status_event(
            order_id=order.id,
            from_status=None,
            to_status="PLACED",
            actor=f"user:{user_id}",
            note="Order placed after two-phase confirmation.",
        )
        self.carts.clear_items(cart)
        self.audit.record(
            user_id=user_id,
            event_type="order_placed",
            resource_type="order",
            resource_id=order.id,
            decision={"restaurant_id": rest.id, "total_amount": total_amount, "eta_minutes": eta_min},
        )
        self.db.commit()
        out = self._serialize_order(order)
        order_event_hub.publish(out.user_id, out.model_dump(mode="json"))
        return out

    def list_orders(self, user_id: str) -> list[OrderOut]:
        orders = self.orders.list_orders_for_user(user_id)
        if not orders:
            return []
        order_ids = [o.id for o in orders]
        rest_ids = list({o.restaurant_id for o in orders})
        rests_map = self.catalog.get_restaurants_map(rest_ids)
        items_map = self.orders.get_order_items_map(order_ids)
        history_map = self.orders.get_status_history_map(order_ids)
        out: list[OrderOut] = []
        for order in orders:
            rest = rests_map.get(order.restaurant_id)
            out.append(
                OrderOut(
                    id=order.id,
                    user_id=order.user_id,
                    restaurant_id=order.restaurant_id,
                    restaurant_name=rest.name if rest else order.restaurant_id,
                    status=order.status,
                    subtotal=order.subtotal,
                    delivery_fee=order.delivery_fee,
                    total_amount=order.total_amount,
                    eta_minutes=order.eta_minutes,
                    delivery_address_text=order.delivery_address_text,
                    delivery_lat=order.delivery_lat,
                    delivery_lng=order.delivery_lng,
                    items=[
                        OrderItemOut(
                            dish_id=i.dish_id,
                            name=i.dish_name_snapshot,
                            unit_price=i.unit_price_snapshot,
                            quantity=i.quantity,
                            line_total=i.line_total,
                        )
                        for i in items_map.get(order.id, [])
                    ],
                    status_history=[
                        OrderStatusHistoryOut(
                            from_status=h.from_status,
                            to_status=h.to_status,
                            actor=h.actor,
                            note=h.note,
                            created_at=h.created_at,
                        )
                        for h in history_map.get(order.id, [])
                    ],
                    created_at=order.created_at,
                    updated_at=order.updated_at,
                )
            )
        return out

    def track_order(self, user_id: str, order_id: str) -> OrderOut:
        order = self.orders.get_order_by_id(order_id)
        if not order:
            raise NotFoundError("Order", order_id)
        if order.user_id != user_id:
            raise ForbiddenError("You cannot view another user's order.")
        return self._serialize_order(order)

    def cancel_order(self, user_id: str, order_id: str, reason: str = "Cancelled by user") -> OrderOut:
        order = self.orders.get_order_by_id(order_id, for_update=True)
        if not order:
            raise NotFoundError("Order", order_id)
        if order.user_id != user_id:
            raise ForbiddenError("You cannot cancel another user's order.")
        allowed, msg = can_cancel(order.status)
        if not allowed:
            raise ConflictError("CANNOT_CANCEL_ORDER", msg, details={"status": order.status})

        prev = order.status
        order.status = "CANCELLED"
        self.orders.add_status_event(
            order_id=order.id,
            from_status=prev,
            to_status="CANCELLED",
            actor=f"user:{user_id}",
            note=reason,
        )
        self.audit.record(
            user_id=user_id,
            event_type="order_cancelled",
            resource_type="order",
            resource_id=order.id,
            decision={"from_status": prev, "reason": reason},
        )
        self.db.commit()
        out = self._serialize_order(order)
        order_event_hub.publish(out.user_id, out.model_dump(mode="json"))
        return out

    def transition_status(
        self, order_id: str, *, to_status: str, actor: str = "simulator", note: str = ""
    ) -> OrderOut:
        order = self.orders.get_order_by_id(order_id, for_update=True)
        if not order:
            raise NotFoundError("Order", order_id)
        if not can_transition(order.status, to_status):
            raise ConflictError(
                "INVALID_ORDER_TRANSITION",
                f"Cannot transition order from {order.status} to {to_status}.",
                details={"from_status": order.status, "to_status": to_status},
            )
        prev = order.status
        order.status = to_status
        self.orders.add_status_event(
            order_id=order.id,
            from_status=prev,
            to_status=to_status,
            actor=actor,
            note=note or f"Advanced to {to_status}.",
        )
        self.db.commit()
        out = self._serialize_order(order)
        order_event_hub.publish(out.user_id, out.model_dump(mode="json"))
        return out
