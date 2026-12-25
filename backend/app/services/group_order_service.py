"""Group orders service: shared-link group carts with per-participant safety enforcement."""

from __future__ import annotations

import hashlib
import secrets
from datetime import datetime, timedelta, timezone
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.cache import get_catalog_snapshot
from app.core.clock import Clock, SystemClock, is_restaurant_open_now
from app.core.config import get_settings
from app.core.exceptions import (
    ConflictError,
    ForbiddenError,
    GuardrailViolationError,
    NotFoundError,
)
from app.guardrails.allergen import evaluate_allergen_safety
from app.guardrails.diet import evaluate_diet_safety
from app.models.commerce import CartItem
from app.models.group_order import GroupOrder, GroupOrderItem
from app.repositories.cart_repo import CartRepository
from app.repositories.user_repo import UserRepository
from app.services.cart_service import CartService
from app.services.eta_service import evaluate_delivery_feasibility, resolve_user_location

GROUP_TTL_HOURS = 2


def _ensure_utc(dt: datetime) -> datetime:
    return dt if dt.tzinfo is not None else dt.replace(tzinfo=timezone.utc)


def _display_name_for_user(db: Session, user_id: str) -> str:
    user = UserRepository(db).get_by_id(user_id)
    if user and (user.full_name or "").strip():
        return user.full_name.strip()
    if user and user.email:
        return user.email.split("@")[0].capitalize()
    return "Friend"


class GroupOrderService:
    def __init__(self, db: Session, clock: Clock | None = None) -> None:
        self.db = db
        self.clock = clock or SystemClock()
        self.users = UserRepository(db)
        self.carts = CartRepository(db)
        self.cart_service = CartService(db, clock=self.clock)
        self.settings = get_settings()

    def _get_group_by_code(self, share_code: str, *, for_update: bool = False) -> GroupOrder:
        stmt = select(GroupOrder).where(GroupOrder.share_code == share_code)
        if for_update:
            stmt = stmt.with_for_update()
        group = self.db.execute(stmt).scalar_one_or_none()
        if not group:
            raise NotFoundError("Group order", share_code)
        return group

    def _serialize(self, group: GroupOrder, *, viewer_user_id: str) -> dict[str, Any]:
        snap = get_catalog_snapshot(self.db)
        rest = snap.restaurants_by_id.get(group.restaurant_id)
        rows = list(
            self.db.execute(
                select(GroupOrderItem)
                .where(GroupOrderItem.group_order_id == group.id)
                .order_by(GroupOrderItem.created_at.asc())
            ).scalars().all()
        )
        open_now = False
        open_reason = "Unknown restaurant"
        if rest:
            open_now, open_reason = is_restaurant_open_now(
                is_open_flag=rest.is_open,
                open_start_min=rest.open_start_min,
                open_end_min=rest.open_end_min,
                now_ist=self.clock.now_ist(),
            )
        subtotal = sum(r.unit_price_snapshot * r.quantity for r in rows)
        delivery_fee = self.settings.delivery_fee_inr if rows else 0

        by_participant: dict[str, dict[str, Any]] = {}
        items_out: list[dict[str, Any]] = []
        for r in rows:
            item_dict = {
                "id": r.id,
                "participant_name": r.participant_name,
                "is_mine": r.participant_user_id == viewer_user_id,
                "dish_id": r.dish_id,
                "dish_name": r.dish_name_snapshot,
                "unit_price": r.unit_price_snapshot,
                "quantity": r.quantity,
                "line_total": r.unit_price_snapshot * r.quantity,
            }
            items_out.append(item_dict)
            pkey = hashlib.sha256(f"{group.id}:{r.participant_user_id}".encode("utf-8")).hexdigest()[:12]
            bucket = by_participant.get(r.participant_user_id)
            if bucket is None:
                bucket = {
                    "participant_key": pkey,
                    "name": r.participant_name,
                    "items": [],
                }
                by_participant[r.participant_user_id] = bucket
            bucket["items"].append(item_dict)

        expired = _ensure_utc(group.expires_at) < datetime.now(timezone.utc)
        return {
            "id": group.id,
            "share_code": group.share_code,
            "share_path": f"/group/{group.share_code}",
            "title": group.title,
            "restaurant_id": group.restaurant_id,
            "restaurant_name": rest.name if rest else group.restaurant_id,
            "restaurant_city": rest.city if rest else "",
            "is_orderable_now": open_now,
            "open_status_reason": open_reason,
            "status": group.status,
            "is_expired": expired,
            "is_host": group.host_user_id == viewer_user_id,
            "items": items_out,
            "participants": [
                {
                    "participant_key": b["participant_key"],
                    "name": b["name"],
                    "item_count": sum(i["quantity"] for i in b["items"]),
                    "subtotal": sum(i["line_total"] for i in b["items"]),
                    "items": b["items"],
                }
                for b in by_participant.values()
            ],
            "item_count": sum(r.quantity for r in rows),
            "subtotal": subtotal,
            "delivery_fee": delivery_fee,
            "total_amount": subtotal + delivery_fee,
            "expires_at": _ensure_utc(group.expires_at).isoformat(),
            "created_at": _ensure_utc(group.created_at).isoformat(),
        }

    def create_group(
        self,
        host_user_id: str,
        *,
        restaurant_id: str,
        title: str = "Group Order",
    ) -> dict[str, Any]:
        snap = get_catalog_snapshot(self.db)
        rest = snap.restaurants_by_id.get(restaurant_id)
        if not rest:
            raise NotFoundError("Restaurant", restaurant_id)
        if not rest.is_open:
            raise GuardrailViolationError(
                "RESTAURANT_CLOSED",
                f"Cannot create a group order for permanently closed restaurant '{rest.name}'.",
            )
        share_code = secrets.token_urlsafe(6).replace("-", "").replace("_", "")[:10]
        while self.db.execute(select(GroupOrder.id).where(GroupOrder.share_code == share_code)).scalar_one_or_none():
            share_code = secrets.token_urlsafe(6).replace("-", "").replace("_", "")[:10]

        clean_title = (title or "Group Order").strip()[:120] or "Group Order"
        group = GroupOrder(
            share_code=share_code,
            host_user_id=host_user_id,
            restaurant_id=rest.id,
            title=clean_title,
            status="OPEN",
            expires_at=datetime.now(timezone.utc) + timedelta(hours=GROUP_TTL_HOURS),
        )
        self.db.add(group)
        self.db.commit()
        self.db.refresh(group)
        return self._serialize(group, viewer_user_id=host_user_id)

    def list_my_groups(self, user_id: str) -> list[dict[str, Any]]:
        hosted = list(
            self.db.execute(
                select(GroupOrder)
                .where(GroupOrder.host_user_id == user_id)
                .order_by(GroupOrder.created_at.desc())
            ).scalars().all()
        )
        joined_ids = set(
            self.db.execute(
                select(GroupOrderItem.group_order_id).where(GroupOrderItem.participant_user_id == user_id)
            ).scalars().all()
        )
        seen = {g.id for g in hosted}
        extra = [
            g
            for g in (
                self.db.execute(
                    select(GroupOrder).where(GroupOrder.id.in_(joined_ids))
                ).scalars().all()
                if joined_ids
                else []
            )
            if g.id not in seen
        ]
        all_groups = sorted(hosted + extra, key=lambda g: _ensure_utc(g.created_at), reverse=True)
        return [self._serialize(g, viewer_user_id=user_id) for g in all_groups]

    def get_group(self, share_code: str, *, viewer_user_id: str) -> dict[str, Any]:
        group = self._get_group_by_code(share_code)
        return self._serialize(group, viewer_user_id=viewer_user_id)

    def add_item(
        self,
        share_code: str,
        *,
        user_id: str,
        dish_id: str,
        quantity: int = 1,
    ) -> dict[str, Any]:
        if quantity < 1 or quantity > self.settings.max_item_quantity:
            raise GuardrailViolationError(
                "INVALID_QUANTITY",
                f"Quantity must be between 1 and {self.settings.max_item_quantity}.",
            )
        group = self._get_group_by_code(share_code, for_update=True)
        if group.status != "OPEN":
            raise ConflictError("GROUP_NOT_OPEN", f"This group order is {group.status} and no longer accepts items.")
        if _ensure_utc(group.expires_at) < datetime.now(timezone.utc):
            raise GuardrailViolationError("GROUP_EXPIRED", "This group order link has expired.")

        snap = get_catalog_snapshot(self.db)
        dish = snap.dishes_by_id.get(dish_id)
        if not dish:
            raise NotFoundError("Dish", dish_id)
        if dish.restaurant_id != group.restaurant_id:
            raise GuardrailViolationError(
                "WRONG_RESTAURANT",
                "All items in a group order must come from the group's selected restaurant.",
            )
        rest = snap.restaurants_by_id.get(group.restaurant_id)
        if not rest:
            raise NotFoundError("Restaurant", group.restaurant_id)

        open_now, open_reason = is_restaurant_open_now(
            is_open_flag=rest.is_open,
            open_start_min=rest.open_start_min,
            open_end_min=rest.open_end_min,
            now_ist=self.clock.now_ist(),
        )
        if not open_now:
            raise GuardrailViolationError(
                "RESTAURANT_CLOSED",
                f"Cannot add '{dish.name}' from '{rest.name}': {open_reason}",
            )

        # Enforce THIS participant's own diet & allergen rules (blank=UNKNOWN excluded!)
        profile = self.users.get_profile(user_id)
        if not profile:
            raise NotFoundError("Profile", user_id)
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
            dish_allergens=snap.get_allergens(dish.id),
            user_allergens=list(profile.allergens or []),
        )
        if not a_res.allowed:
            raise GuardrailViolationError(
                "ALLERGEN_UNKNOWN" if a_res.unknown_allergens else "ALLERGEN_VIOLATION",
                a_res.reason,
            )

        existing = self.db.execute(
            select(GroupOrderItem).where(
                GroupOrderItem.group_order_id == group.id,
                GroupOrderItem.participant_user_id == user_id,
                GroupOrderItem.dish_id == dish.id,
            )
        ).scalar_one_or_none()
        if existing:
            new_qty = existing.quantity + quantity
            if new_qty > self.settings.max_item_quantity:
                raise GuardrailViolationError(
                    "INVALID_QUANTITY",
                    f"Quantity cannot exceed {self.settings.max_item_quantity}.",
                )
            existing.quantity = new_qty
        else:
            self.db.add(
                GroupOrderItem(
                    group_order_id=group.id,
                    participant_user_id=user_id,
                    participant_name=_display_name_for_user(self.db, user_id),
                    dish_id=dish.id,
                    dish_name_snapshot=dish.name,
                    unit_price_snapshot=dish.price,
                    quantity=quantity,
                )
            )
        self.db.commit()
        return self._serialize(group, viewer_user_id=user_id)

    def remove_item(self, share_code: str, *, user_id: str, item_id: str) -> dict[str, Any]:
        group = self._get_group_by_code(share_code, for_update=True)
        if group.status != "OPEN":
            raise ConflictError("GROUP_NOT_OPEN", f"Cannot edit items when group order is {group.status}.")
        if _ensure_utc(group.expires_at) < datetime.now(timezone.utc):
            raise GuardrailViolationError("GROUP_EXPIRED", "This group order link has expired.")
        item = self.db.execute(
            select(GroupOrderItem).where(
                GroupOrderItem.id == item_id,
                GroupOrderItem.group_order_id == group.id,
            )
        ).scalar_one_or_none()
        if not item:
            raise NotFoundError("Group order item", item_id)
        if item.participant_user_id != user_id and group.host_user_id != user_id:
            raise ForbiddenError("You can only remove your own items from a group order.")
        self.db.delete(item)
        self.db.commit()
        return self._serialize(group, viewer_user_id=user_id)

    def import_to_host_cart(self, share_code: str, *, host_user_id: str) -> dict[str, Any]:
        """Host-only: lock group order and copy aggregated items into host's cart for explicit preview/confirm."""
        group = self._get_group_by_code(share_code, for_update=True)
        if group.host_user_id != host_user_id:
            raise ForbiddenError("Only the group order host can move items to checkout.")
        if group.status != "OPEN":
            raise ConflictError("GROUP_NOT_OPEN", f"This group order is already {group.status}.")
        if _ensure_utc(group.expires_at) < datetime.now(timezone.utc):
            raise GuardrailViolationError("GROUP_EXPIRED", "This group order link has expired.")
        rows = list(
            self.db.execute(
                select(GroupOrderItem).where(GroupOrderItem.group_order_id == group.id)
            ).scalars().all()
        )
        if not rows:
            raise GuardrailViolationError("EMPTY_GROUP", "Add at least one item before moving to cart.")

        snap = get_catalog_snapshot(self.db)
        rest = snap.restaurants_by_id.get(group.restaurant_id)
        if not rest:
            raise NotFoundError("Restaurant", group.restaurant_id)
        open_now, open_reason = is_restaurant_open_now(
            is_open_flag=rest.is_open,
            open_start_min=rest.open_start_min,
            open_end_min=rest.open_end_min,
            now_ist=self.clock.now_ist(),
        )
        if not open_now:
            raise GuardrailViolationError("RESTAURANT_CLOSED", open_reason)

        profile = self.users.get_profile(host_user_id)
        if not profile:
            raise NotFoundError("Profile", host_user_id)
        addr = self.users.get_default_address(host_user_id)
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
            max_prep_minutes=0,
        )
        if not delivery_check.allowed:
            raise GuardrailViolationError(delivery_check.code, delivery_check.reason)

        # Aggregate quantities per dish_id and reject exceeding max_item_quantity (never silently clamp)
        qty_by_dish: dict[str, int] = {}
        for r in rows:
            next_qty = qty_by_dish.get(r.dish_id, 0) + r.quantity
            if next_qty > self.settings.max_item_quantity:
                raise GuardrailViolationError(
                    "INVALID_QUANTITY",
                    f"Combined quantity for '{r.dish_name_snapshot}' ({next_qty}) exceeds the maximum of {self.settings.max_item_quantity}.",
                )
            qty_by_dish[r.dish_id] = next_qty

        # Enforce host's own diet & allergen rules BEFORE replacing host's cart or locking the group
        # so the host never ends up with an un-orderable cart that fails preview_order.
        blocked_for_host: list[str] = []
        for dish_id in qty_by_dish:
            dish = snap.dishes_by_id.get(dish_id)
            if not dish:
                raise NotFoundError("Dish", dish_id)
            d_res = evaluate_diet_safety(
                dish_name=dish.name,
                veg_type=dish.veg_type,
                jain_friendly=dish.jain_friendly,
                user_diet=profile.diet,
            )
            if not d_res.allowed:
                blocked_for_host.append(d_res.reason)
                continue
            a_res = evaluate_allergen_safety(
                dish_name=dish.name,
                dish_allergens_known=dish.allergens_known,
                dish_allergens=snap.get_allergens(dish.id),
                user_allergens=list(profile.allergens or []),
            )
            if not a_res.allowed:
                blocked_for_host.append(a_res.reason)
        if blocked_for_host:
            raise GuardrailViolationError(
                "HOST_SAFETY_CONFLICT",
                "Cannot move group items into your personal cart because some items conflict with your profile: "
                + " | ".join(blocked_for_host[:3]),
            )

        cart = self.carts.get_or_create_cart(host_user_id, for_update=True)
        self.carts.clear_items(cart)
        cart.restaurant_id = rest.id
        for dish_id, qty in qty_by_dish.items():
            self.db.add(CartItem(cart_id=cart.id, dish_id=dish_id, quantity=qty))
        cart.version += 1

        group.status = "LOCKED"
        group.locked_at = datetime.now(timezone.utc)
        self.db.commit()

        return {
            "group": self._serialize(group, viewer_user_id=host_user_id),
            "cart": self.cart_service.get_summary(host_user_id).model_dump(),
        }

    def cancel_group(self, share_code: str, *, host_user_id: str) -> dict[str, Any]:
        group = self._get_group_by_code(share_code, for_update=True)
        if group.host_user_id != host_user_id:
            raise ForbiddenError("Only the group order host can cancel this group order.")
        if group.status != "OPEN":
            raise ConflictError("GROUP_NOT_OPEN", f"Cannot cancel a group order that is already {group.status}.")
        group.status = "CANCELLED"
        self.db.commit()
        return self._serialize(group, viewer_user_id=host_user_id)
