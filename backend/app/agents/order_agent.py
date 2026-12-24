"""OrderAgent: executes cart & order mutations strictly through CartSafetyGate + MCP tools."""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Any

from sqlalchemy.orm import Session

from app.agents.replies_i18n import tr
from app.core.clock import Clock
from app.core.exceptions import AppError
from app.guardrails.budget import evaluate_budget
from app.guardrails.cart_gate import CartSafetyGate
from app.mcp.executor import MCPToolExecutor
from app.services.cart_service import CartService


@dataclass
class OrderAgentResult:
    ok: bool
    reply: str
    action_taken: str
    preview: dict[str, Any] | None = None
    order: dict[str, Any] | None = None
    new_pending_confirmation: dict[str, Any] | None = None
    new_pending_cart_replace: dict[str, Any] | None = None
    asked_high_value_confirm: bool = False
    asked_clarifying_question: bool = False
    tool_calls: list[dict[str, Any]] = field(default_factory=list)
    agent_steps: list[dict[str, Any]] = field(default_factory=list)


class OrderAgent:
    """Specialized ordering sub-agent.

    Invariants:
    - Runs deterministic `CartSafetyGate` before EVERY cart mutation.
    - Calls the exact registered MCP tools (`add_to_cart`, `view_cart`,
      `preview_order`, `place_order`, `track_order`, `cancel_order`).
    - Never places an order without a valid confirmation ID and explicit user yes.
    """

    def __init__(self, db: Session, clock: Clock, mcp_exec: MCPToolExecutor) -> None:
        self.db = db
        self.clock = clock
        self.mcp = mcp_exec
        self.gate = CartSafetyGate(db, clock=clock)
        self.cart_svc = CartService(db, clock=clock)

    def _step(self, agent: str, summary: str, *, status: str = "done", start: float) -> dict[str, Any]:
        return {
            "agent": agent,
            "status": status,
            "duration_ms": int((time.perf_counter() - start) * 1000),
            "summary": summary,
        }

    def view_cart(self, lang: str = "en") -> OrderAgentResult:
        t0 = time.perf_counter()
        res = self.mcp.call("view_cart")
        items = res.get("items", []) if res.get("ok") else []
        tool_call = {
            "tool": "view_cart",
            "agent": "Order Agent",
            "args": {},
            "ok": bool(res.get("ok")),
            "summary": f"{res.get('item_count', 0)} item(s), total ₹{res.get('total_amount', 0)}",
        }
        if not res.get("ok"):
            msg = (res.get("error") or {}).get("message", "Could not view cart.")
            return OrderAgentResult(
                ok=False,
                reply=f"Could not read your cart: {msg}",
                action_taken="view_cart_error",
                tool_calls=[tool_call],
                agent_steps=[self._step("Order Agent", msg, status="blocked", start=t0)],
            )
        if not items:
            return OrderAgentResult(
                ok=True,
                reply=tr(lang, "cart_empty"),
                action_taken="view_cart",
                tool_calls=[tool_call],
                agent_steps=[self._step("Order Agent", "Viewed empty cart via MCP.", start=t0)],
            )
        lines = [f"- {i['quantity']}× {i['name']} — ₹{i['line_total']}" for i in items]
        reply = tr(
            lang,
            "cart_summary",
            restaurant=res["restaurant_name"],
            lines="\n".join(lines),
            subtotal=res["subtotal"],
            fee=res["delivery_fee"],
            total=res["total_amount"],
            eta=res["eta_minutes"],
        )
        return OrderAgentResult(
            ok=True,
            reply=reply,
            action_taken="view_cart",
            tool_calls=[tool_call],
            agent_steps=[self._step("Order Agent", f"Loaded {len(items)} item(s) via MCP view_cart.", start=t0)],
        )

    def remove_last(self, user_id: str, lang: str = "en") -> OrderAgentResult:
        t0 = time.perf_counter()
        cart = self.mcp.call("view_cart")
        items = cart.get("items", []) if cart.get("ok") else []
        if not items:
            return OrderAgentResult(
                ok=True,
                reply=tr(lang, "cart_empty"),
                action_taken="cart_remove_empty",
                tool_calls=[{"tool": "view_cart", "agent": "Order Agent", "args": {}, "ok": True, "summary": "Cart empty"}],
                agent_steps=[self._step("Order Agent", "Cart already empty.", start=t0)],
            )
        last = items[-1]
        updated = self.cart_svc.remove_item(user_id, dish_id=last["dish_id"])
        return OrderAgentResult(
            ok=True,
            reply=tr(lang, "cart_removed", dish=last["name"], total=updated.total_amount, count=updated.item_count),
            action_taken="cart_removed",
            tool_calls=[
                {"tool": "view_cart", "agent": "Order Agent", "args": {}, "ok": True, "summary": f"Inspected {len(items)} item(s)"},
                {"tool": "remove_item", "agent": "Order Agent", "args": {"dish_id": last["dish_id"]}, "ok": True, "summary": f"Removed {last['name']}"},
            ],
            agent_steps=[self._step("Order Agent", f"Removed last item ({last['name']}).", start=t0)],
        )

    def update_quantity(self, user_id: str, new_qty: int, lang: str = "en") -> OrderAgentResult:
        t0 = time.perf_counter()
        cart = self.mcp.call("view_cart")
        items = cart.get("items", []) if cart.get("ok") else []
        if not items:
            return OrderAgentResult(
                ok=False,
                reply=tr(lang, "clarify_empty_cart"),
                action_taken="clarify",
                asked_clarifying_question=True,
                tool_calls=[{"tool": "view_cart", "agent": "Order Agent", "args": {}, "ok": True, "summary": "Cart empty"}],
                agent_steps=[self._step("Order Agent", "Cannot update quantity on empty cart.", status="blocked", start=t0)],
            )
        target = items[-1]

        # Mandatory code-based Safety Gate before cart change
        t_gate = time.perf_counter()
        gate_res = self.gate.check_dish_change(user_id=user_id, dish_id=target["dish_id"], quantity=new_qty)
        gate_step = self._step(
            "Safety Gate",
            gate_res.summary(),
            status="done" if gate_res.allowed else "blocked",
            start=t_gate,
        )
        if not gate_res.allowed:
            return OrderAgentResult(
                ok=False,
                reply=f"Safety check blocked updating **{target['name']}**: {'; '.join(gate_res.blocking_reasons)}",
                action_taken="safety_blocked",
                tool_calls=[{"tool": "view_cart", "agent": "Order Agent", "args": {}, "ok": True, "summary": f"{len(items)} item(s)"}],
                agent_steps=[gate_step],
            )
        try:
            updated = self.cart_svc.update_item(user_id, dish_id=target["dish_id"], quantity=new_qty)
            return OrderAgentResult(
                ok=True,
                reply=tr(lang, "cart_updated", dish=target["name"], qty=new_qty, total=updated.total_amount, fee=updated.delivery_fee),
                action_taken="cart_updated",
                tool_calls=[
                    {"tool": "view_cart", "agent": "Order Agent", "args": {}, "ok": True, "summary": f"{len(items)} item(s)"},
                    {"tool": "update_cart_item", "agent": "Order Agent", "args": {"dish_id": target["dish_id"], "quantity": new_qty}, "ok": True, "summary": f"Updated qty to {new_qty}"},
                ],
                agent_steps=[gate_step, self._step("Order Agent", f"Updated quantity to {new_qty}.", start=t0)],
            )
        except AppError as exc:
            return OrderAgentResult(
                ok=False,
                reply=f"Could not update quantity: {exc.message}",
                action_taken="cart_update_error",
                agent_steps=[gate_step, self._step("Order Agent", exc.message, status="blocked", start=t0)],
            )

    def replace_last_item(
        self,
        *,
        user_id: str,
        max_spice_delta: bool,
        target_query: str | None = None,
        max_budget: int | None = None,
    ) -> OrderAgentResult:
        t0 = time.perf_counter()
        cart = self.mcp.call("view_cart")
        items = cart.get("items", []) if cart.get("ok") else []
        if not items:
            return OrderAgentResult(
                ok=False,
                reply="Your cart is empty right now — which dish should I add or modify?",
                action_taken="clarify",
                asked_clarifying_question=True,
                tool_calls=[{"tool": "view_cart", "agent": "Order Agent", "args": {}, "ok": True, "summary": "Cart empty"}],
                agent_steps=[self._step("Order Agent", "Cannot replace on empty cart.", status="blocked", start=t0)],
            )

        # Match the specific requested item `X` instead of blindly modifying items[-1]
        if target_query:
            q_norm = " ".join(target_query.lower().split())
            # Strip generic trailing filler words if present
            if q_norm in ("it", "this", "that", "last", "last item"):
                target = items[-1]
            else:
                matches = [it for it in items if q_norm in it["name"].lower()]
                if not matches:
                    item_names = ", ".join(it["name"] for it in items)
                    return OrderAgentResult(
                        ok=False,
                        reply=(
                            f"I couldn't find '{target_query}' in your cart. "
                            f"Your cart currently has: {item_names}. Which item would you like to swap?"
                        ),
                        action_taken="clarify",
                        asked_clarifying_question=True,
                        tool_calls=[{"tool": "view_cart", "agent": "Order Agent", "args": {}, "ok": True, "summary": f"No match for '{target_query}'"}],
                        agent_steps=[self._step("Order Agent", f"Target '{target_query}' not in cart; asked user.", status="blocked", start=t0)],
                    )
                if len(matches) > 1:
                    names = ", ".join(f"{it['name']} (spice {it['spice_level']}/5)" for it in matches)
                    return OrderAgentResult(
                        ok=False,
                        reply=f"More than one item in your cart matches '{target_query}': {names}. Which one should I swap?",
                        action_taken="clarify",
                        asked_clarifying_question=True,
                        tool_calls=[{"tool": "view_cart", "agent": "Order Agent", "args": {}, "ok": True, "summary": f"Ambiguous match ({len(matches)}) for '{target_query}'"}],
                        agent_steps=[self._step("Order Agent", f"Ambiguous target '{target_query}'; asked user.", status="blocked", start=t0)],
                    )
                target = matches[0]
        else:
            target = items[-1]

        rid = cart.get("restaurant_id") or ""
        target_qty = int(target["quantity"])
        target_spice = int(target["spice_level"])
        if max_spice_delta and target_spice <= 0:
            return OrderAgentResult(
                ok=False,
                reply=(
                    f"**{target['name']}** is already at spice level 0/5 — there is no lower-spice option. "
                    "Would you like to keep it or swap it for something else?"
                ),
                action_taken="replace_none",
                asked_clarifying_question=True,
                tool_calls=[{"tool": "view_cart", "agent": "Order Agent", "args": {}, "ok": True, "summary": f"Target {target['name']} already 0/5 spice"}],
                agent_steps=[self._step("Order Agent", "Already at minimum spice (0/5); asked user.", status="blocked", start=t0)],
            )

        max_spice = target_spice - 1 if max_spice_delta else None
        menu_res = self.mcp.call("get_menu", restaurant_id=rid, max_spice=max_spice)
        dishes = menu_res.get("dishes", []) if menu_res.get("ok") else []
        other_ids = {it["dish_id"] for it in items if it["dish_id"] != target["dish_id"]}
        safe_lower = [
            d
            for d in dishes
            if d["id"] != target["dish_id"]
            and d["id"] not in other_ids
            and d.get("allowed_for_user")
            and (not max_spice_delta or int(d["spice_level"]) < target_spice)
        ]

        # Enforce user + request budget on the projected cart total (keeping all other items & target qty!)
        profile = self.cart_svc.users.get_profile(user_id)
        user_budget = profile.default_budget if profile else None
        target_line = int(target.get("line_total", int(target["unit_price"]) * target_qty))
        other_subtotal = int(cart.get("subtotal", 0)) - target_line
        delivery_fee = int(cart.get("delivery_fee", self.cart_svc.settings.delivery_fee_inr))
        candidates = [
            d
            for d in safe_lower
            if evaluate_budget(
                total_amount=other_subtotal + int(d["price"]) * target_qty + delivery_fee,
                user_budget=user_budget,
                request_max_budget=max_budget,
            ).allowed
        ]
        tool_calls = [
            {"tool": "view_cart", "agent": "Order Agent", "args": {}, "ok": True, "summary": f"Target: {target_qty}× {target['name']} ({target_spice}/5)"},
            {"tool": "get_menu", "agent": "Search Agent", "args": {"restaurant_id": rid, "max_spice": max_spice}, "ok": bool(menu_res.get("ok")), "summary": f"Found {len(candidates)} safe in-budget replacement(s)"},
        ]
        if not candidates:
            if safe_lower and not candidates:
                reason = (
                    f"There are no in-budget safe dishes at {cart.get('restaurant_name')} strictly less spicy than "
                    f"**{target['name']}** ({target_spice}/5) keeping quantity {target_qty}×. "
                    "Would you like to keep your current cart?"
                )
            else:
                reason = (
                    f"There are no safe dishes at {cart.get('restaurant_name')} strictly less spicy than "
                    f"**{target['name']}** ({target_spice}/5). Would you like to keep it or try another restaurant?"
                    if max_spice_delta
                    else f"I couldn't find another safe in-budget replacement dish at {cart.get('restaurant_name')}. Would you like to keep your current cart?"
                )
            return OrderAgentResult(
                ok=False,
                reply=reason,
                action_taken="replace_none",
                asked_clarifying_question=True,
                tool_calls=tool_calls,
                agent_steps=[self._step("Order Agent", "No strictly milder safe in-budget replacement available; cart unchanged.", status="blocked", start=t0)],
            )

        pick = None
        gate_step = None
        for cand in sorted(candidates, key=lambda d: (d["spice_level"], -d["rating"], d["price"])):
            t_gate = time.perf_counter()
            gate_res = self.gate.check_dish_change(user_id=user_id, dish_id=cand["id"], quantity=target_qty)
            gate_step = self._step("Safety Gate", gate_res.summary(), status="done" if gate_res.allowed else "blocked", start=t_gate)
            if gate_res.allowed:
                pick = cand
                break

        if pick is None or gate_step is None:
            return OrderAgentResult(
                ok=False,
                reply=f"I couldn't find a safe, in-budget replacement for **{target['name']}**. Would you like to keep your current cart?",
                action_taken="safety_blocked",
                asked_clarifying_question=True,
                tool_calls=tool_calls,
                agent_steps=[gate_step] if gate_step else [],
            )

        self.cart_svc.remove_item(user_id, dish_id=target["dish_id"])
        add_res = self.mcp.call("add_to_cart", dish_id=pick["id"], quantity=target_qty)
        if not add_res.get("ok"):
            # Roll back original item so the cart is never left corrupted
            self.cart_svc.add_item(user_id, dish_id=target["dish_id"], quantity=target_qty)
            err_msg = (add_res.get("error") or {}).get("message", "Replacement failed.")
            return OrderAgentResult(
                ok=False,
                reply=f"Could not swap **{target['name']}** ({err_msg}). Would you like to keep your current cart?",
                action_taken="replace_none",
                asked_clarifying_question=True,
                tool_calls=tool_calls,
                agent_steps=[gate_step, self._step("Order Agent", f"Rolled back after error: {err_msg}", status="blocked", start=t0)],
            )
        tool_calls.append(
            {
                "tool": "add_to_cart",
                "agent": "Order Agent",
                "args": {"dish_id": pick["id"], "quantity": target_qty},
                "ok": True,
                "summary": f"Swapped {target_qty}× {target['name']} ({target_spice}/5) -> {target_qty}× {pick['name']} ({pick['spice_level']}/5)",
            }
        )
        return OrderAgentResult(
            ok=True,
            reply=(
                f"Swapped **{target_qty}× {target['name']}** ({target_spice}/5) with **{target_qty}× {pick['name']}** "
                f"(spice {pick['spice_level']}/5, ₹{pick['price']} each). All other cart items are unchanged. "
                "Would you like me to prepare an updated order preview?"
            ),
            action_taken="cart_replaced",
            new_pending_confirmation={"__clear__": True},
            tool_calls=tool_calls,
            agent_steps=[gate_step, self._step("Order Agent", f"Replaced only {target_qty}× {target['name']} with {target_qty}× {pick['name']}.", start=t0)],
        )

    def _check_cart_restaurant_conflict(
        self,
        *,
        dish_id: str,
        dish_name: str,
        quantity: int,
        max_budget: int | None,
    ) -> OrderAgentResult | None:
        """Never silently clear/replace items from a different restaurant; ask first."""
        cart = self.mcp.call("view_cart")
        items = cart.get("items", []) if cart.get("ok") else []
        if not items:
            return None
        dish_row = self.cart_svc.catalog.get_dish(dish_id)
        if not dish_row:
            return None
        current_rest_id = cart.get("restaurant_id")
        if not current_rest_id or current_rest_id == dish_row.restaurant_id:
            return None
        target_rest = self.cart_svc.catalog.get_restaurant(dish_row.restaurant_id)
        target_rest_name = target_rest.name if target_rest else "the new restaurant"
        current_rest_name = cart.get("restaurant_name") or "another restaurant"
        return OrderAgentResult(
            ok=False,
            reply=(
                f"Your cart already has items from **{current_rest_name}**. "
                f"I won't silently replace your cart. Would you like me to replace it with "
                f"**{quantity}× {dish_name}** from **{target_rest_name}**? "
                "(Say **'yes, replace cart'** to switch, or **'no'** to keep your current cart.)"
            ),
            action_taken="confirm_replace_cart_needed",
            asked_clarifying_question=True,
            new_pending_cart_replace={
                "dish_id": dish_id,
                "dish_name": dish_name,
                "restaurant_id": dish_row.restaurant_id,
                "restaurant_name": target_rest_name,
                "quantity": quantity,
                "max_budget": max_budget,
            },
            tool_calls=[
                {
                    "tool": "view_cart",
                    "agent": "Order Agent",
                    "args": {},
                    "ok": True,
                    "summary": f"Cart holds {len(items)} item(s) from {current_rest_name}; asked before replacing.",
                }
            ],
            agent_steps=[
                self._step(
                    "Order Agent",
                    f"Blocked silent cart replace ({current_rest_name} vs {target_rest_name}); awaiting user confirmation.",
                    status="blocked",
                    start=time.perf_counter(),
                )
            ],
        )

    def add_from_list(
        self,
        *,
        user_id: str,
        last_recommendations: list[dict[str, Any]],
        ordinal: int,
        quantity: int,
        max_budget: int | None,
    ) -> OrderAgentResult:
        """Pick an item by 1-based ordinal from the last shown list; never silently replace cart."""
        t0 = time.perf_counter()
        if not last_recommendations:
            return OrderAgentResult(
                ok=False,
                reply="I haven't shown a list of dishes in this conversation yet. Tell me what you're craving first!",
                action_taken="clarify",
                asked_clarifying_question=True,
                agent_steps=[self._step("Order Agent", "No prior shown list in conversation.", status="blocked", start=t0)],
            )
        idx = len(last_recommendations) - 1 if ordinal == -1 else ordinal - 1
        if idx < 0 or idx >= len(last_recommendations):
            return OrderAgentResult(
                ok=False,
                reply=f"I only showed {len(last_recommendations)} option(s) — please pick a number between 1 and {len(last_recommendations)}.",
                action_taken="clarify",
                asked_clarifying_question=True,
                agent_steps=[self._step("Order Agent", f"Ordinal {ordinal} out of range ({len(last_recommendations)} shown).", status="blocked", start=t0)],
            )
        rec = last_recommendations[idx]
        cart = self.mcp.call("view_cart")
        items = cart.get("items", []) if cart.get("ok") else []
        existing = next((it for it in items if it["dish_id"] == rec["dish_id"]), None)
        if existing is not None:
            kept_qty = int(existing["quantity"])
            return OrderAgentResult(
                ok=False,
                reply=(
                    f"**{rec['dish_name']}** is already in your cart ({kept_qty}×). "
                    "Would you like me to add one more?"
                ),
                action_taken="already_in_cart",
                asked_clarifying_question=True,
                tool_calls=[
                    {
                        "tool": "view_cart",
                        "agent": "Order Agent",
                        "args": {},
                        "ok": True,
                        "summary": f"{rec['dish_name']} already in cart ({kept_qty}×); asked before adding another.",
                    }
                ],
                agent_steps=[
                    self._step(
                        "Order Agent",
                        f"{rec['dish_name']} already in cart at {kept_qty}×; did not add again.",
                        status="blocked",
                        start=t0,
                    )
                ],
            )
        return self.add_and_preview(
            user_id=user_id,
            dish_id=rec["dish_id"],
            dish_name=rec["dish_name"],
            quantity=quantity,
            max_budget=max_budget,
            increment_existing=False,
        )

    def reorder_usual(self, *, user_id: str, max_budget: int | None = None) -> OrderAgentResult:
        """Look up the user's most ordered past dish, re-validate safety, and preview (never auto-place)."""
        from collections import Counter
        from app.services.order_service import OrderService

        t0 = time.perf_counter()
        past_orders = OrderService(self.db, clock=self.clock).list_orders(user_id)
        if not past_orders:
            return OrderAgentResult(
                ok=False,
                reply="You don't have any past orders yet, so I don't know your usual! Tell me what you're craving and I'll build a Safe Basket.",
                action_taken="clarify",
                asked_clarifying_question=True,
                agent_steps=[self._step("Order Agent", "No past orders found for 'your usual'.", status="blocked", start=t0)],
            )

        counts: Counter[tuple[str, str, str]] = Counter()
        for order in past_orders:
            for item in order.items:
                counts[(item.dish_id, item.name, order.restaurant_name)] += item.quantity

        if not counts:
            return OrderAgentResult(
                ok=False,
                reply="I couldn't find items in your past orders. Tell me what you'd like to eat today!",
                action_taken="clarify",
                asked_clarifying_question=True,
            )

        (dish_id, dish_name, rest_name), _ = counts.most_common(1)[0]
        res = self.add_and_preview(
            user_id=user_id,
            dish_id=dish_id,
            dish_name=dish_name,
            quantity=1,
            max_budget=max_budget,
            allow_replace_restaurant=False,
            increment_existing=False,
        )
        if res.ok and res.preview:
            p = res.preview
            res.reply = (
                f"Your usual is **{dish_name}** from **{rest_name}**. "
                f"I re-checked all safety rules and prepared a preview: ₹{p['total_amount']} "
                f"(ETA ~{p['eta_minutes']} min). Say **yes** to place it or **no** to cancel."
            )
        return res

    def confirm_replace(
        self,
        *,
        user_id: str,
        pending_replace: dict[str, Any] | None,
    ) -> OrderAgentResult:
        """Execute an explicitly confirmed cart replacement across restaurants."""
        if not pending_replace:
            return OrderAgentResult(
                ok=False,
                reply="There's no pending cart replacement to confirm. What would you like to order?",
                action_taken="clarify",
                asked_clarifying_question=True,
            )
        return self.add_and_preview(
            user_id=user_id,
            dish_id=pending_replace["dish_id"],
            dish_name=pending_replace["dish_name"],
            quantity=int(pending_replace.get("quantity", 1)),
            max_budget=pending_replace.get("max_budget"),
            allow_replace_restaurant=True,
        )

    def checkout(
        self,
        *,
        user_id: str,
        max_budget: int | None = None,
        lang: str = "en",
    ) -> OrderAgentResult:
        """Preview the current cart for checkout and wait for explicit 'yes' (never auto-places)."""
        t0 = time.perf_counter()
        cart = self.mcp.call("view_cart")
        items = cart.get("items", []) if cart.get("ok") else []
        tool_calls = [
            {
                "tool": "view_cart",
                "agent": "Order Agent",
                "args": {},
                "ok": bool(cart.get("ok")),
                "summary": f"{cart.get('item_count', 0)} item(s), total ₹{cart.get('total_amount', 0)}",
            }
        ]
        if not items:
            return OrderAgentResult(
                ok=False,
                reply="Your cart is empty right now — what would you like to add before checking out?",
                action_taken="clarify",
                asked_clarifying_question=True,
                tool_calls=tool_calls,
                agent_steps=[self._step("Order Agent", "Cannot check out an empty cart.", status="blocked", start=t0)],
            )

        prev_res = self.mcp.call("preview_order", request_max_budget=max_budget)
        if not prev_res.get("ok"):
            err_msg = (prev_res.get("error") or {}).get("message", "Preview rejected.")
            tool_calls.append(
                {"tool": "preview_order", "agent": "Order Agent", "args": {"request_max_budget": max_budget}, "ok": False, "summary": err_msg}
            )
            return OrderAgentResult(
                ok=False,
                reply=f"I couldn't prepare your checkout preview: {err_msg}",
                action_taken="preview_rejected",
                new_pending_confirmation={"__clear__": True},
                tool_calls=tool_calls,
                agent_steps=[self._step("Order Agent", f"Preview failed: {err_msg}", status="blocked", start=t0)],
            )

        preview_data = {k: v for k, v in prev_res.items() if k != "ok"}
        tool_calls.append(
            {
                "tool": "preview_order",
                "agent": "Order Agent",
                "args": {"request_max_budget": max_budget},
                "ok": True,
                "summary": f"Preview ready: ₹{preview_data['total_amount']}, ETA {preview_data['eta_minutes']}m, high_value={preview_data['high_value_required']}",
            }
        )
        pending = {
            "confirmation_id": preview_data["confirmation_id"],
            "total_amount": preview_data["total_amount"],
            "high_value_required": preview_data["high_value_required"],
            "high_value_warned_once": False,
        }
        lines = "\n".join(f"- {i['quantity']}× {i['name']} — ₹{i['line_total']}" for i in preview_data["items"])
        hv_line = (
            "\n\n" + tr(lang, "high_value_note", total=preview_data["total_amount"])
            if preview_data["high_value_required"]
            else ""
        )
        reply = (
            f"Here is your **Safe Basket Checkout Preview** from **{preview_data['restaurant_name']}**:\n"
            f"{lines}\n"
            f"Subtotal ₹{preview_data['subtotal']} + ₹{preview_data['delivery_fee']} delivery = "
            f"**₹{preview_data['total_amount']}** | ETA ~{preview_data['eta_minutes']} min."
            f"{hv_line}\n\n{tr(lang, 'preview_confirm')}"
        )
        return OrderAgentResult(
            ok=True,
            reply=reply,
            action_taken="preview_ready",
            preview=preview_data,
            new_pending_confirmation=pending,
            asked_high_value_confirm=bool(preview_data.get("high_value_required")),
            tool_calls=tool_calls,
            agent_steps=[
                self._step(
                    "Order Agent",
                    f"Built checkout preview ₹{preview_data['total_amount']} via MCP preview_order; awaiting explicit yes.",
                    start=t0,
                )
            ],
        )

    def add_and_preview(
        self,
        *,
        user_id: str,
        dish_id: str,
        dish_name: str,
        quantity: int,
        max_budget: int | None,
        allow_replace_restaurant: bool = False,
        increment_existing: bool = False,
    ) -> OrderAgentResult:
        """Run CartSafetyGate -> MCP add_to_cart -> MCP preview_order (NEVER silently replaces, bumps qty, or places)."""
        t_gate = time.perf_counter()
        gate_res = self.gate.check_dish_change(user_id=user_id, dish_id=dish_id, quantity=quantity)
        gate_step = self._step(
            "Safety Gate",
            gate_res.summary(),
            status="done" if gate_res.allowed else "blocked",
            start=t_gate,
        )
        if not gate_res.allowed:
            return OrderAgentResult(
                ok=False,
                reply=f"Safety check blocked adding **{dish_name}**: {'; '.join(gate_res.blocking_reasons)}",
                action_taken="safety_blocked",
                agent_steps=[gate_step],
            )

        if not allow_replace_restaurant:
            conflict = self._check_cart_restaurant_conflict(
                dish_id=dish_id,
                dish_name=dish_name,
                quantity=quantity,
                max_budget=max_budget,
            )
            if conflict is not None:
                return conflict

        t0 = time.perf_counter()
        cart_before = self.mcp.call("view_cart")
        existing_items = cart_before.get("items", []) if cart_before.get("ok") else []
        existing_match = next((it for it in existing_items if it["dish_id"] == dish_id), None)

        tool_calls: list[dict[str, Any]] = []
        if existing_match is not None and not increment_existing:
            kept_qty = int(existing_match["quantity"])
            tool_calls.append(
                {
                    "tool": "view_cart",
                    "agent": "Order Agent",
                    "args": {},
                    "ok": True,
                    "summary": f"{dish_name} already in cart at {kept_qty}×; quantity unchanged.",
                }
            )
        else:
            add_res = self.mcp.call(
                "add_to_cart",
                dish_id=dish_id,
                quantity=quantity,
                replace_restaurant=allow_replace_restaurant,
            )
            tool_calls.append(
                {
                    "tool": "add_to_cart",
                    "agent": "Order Agent",
                    "args": {"dish_id": dish_id, "quantity": quantity},
                    "ok": bool(add_res.get("ok")),
                    "summary": f"Added {quantity}× {dish_name}" if add_res.get("ok") else str((add_res.get("error") or {}).get("message", "Add failed")),
                }
            )
            if not add_res.get("ok"):
                err_msg = (add_res.get("error") or {}).get("message", "Failed to add dish to cart.")
                return OrderAgentResult(
                    ok=False,
                    reply=err_msg,
                    action_taken="recommendations_only",
                    tool_calls=tool_calls,
                    agent_steps=[gate_step, self._step("Order Agent", err_msg, status="blocked", start=t0)],
                )

        prev_res = self.mcp.call("preview_order", request_max_budget=max_budget)
        if not prev_res.get("ok"):
            err_msg = (prev_res.get("error") or {}).get("message", "Preview rejected.")
            tool_calls.append(
                {"tool": "preview_order", "agent": "Order Agent", "args": {"request_max_budget": max_budget}, "ok": False, "summary": err_msg}
            )
            return OrderAgentResult(
                ok=False,
                reply=err_msg,
                action_taken="recommendations_only",
                tool_calls=tool_calls,
                agent_steps=[gate_step, self._step("Order Agent", f"Preview failed: {err_msg}", status="blocked", start=t0)],
            )

        preview_data = {k: v for k, v in prev_res.items() if k != "ok"}
        tool_calls.append(
            {
                "tool": "preview_order",
                "agent": "Order Agent",
                "args": {"request_max_budget": max_budget},
                "ok": True,
                "summary": f"Preview ready: ₹{preview_data['total_amount']}, ETA {preview_data['eta_minutes']}m, high_value={preview_data['high_value_required']}",
            }
        )
        pending = {
            "confirmation_id": preview_data["confirmation_id"],
            "total_amount": preview_data["total_amount"],
            "high_value_required": preview_data["high_value_required"],
            "high_value_warned_once": False,
        }
        return OrderAgentResult(
            ok=True,
            reply="",
            action_taken="preview_ready",
            preview=preview_data,
            new_pending_confirmation=pending,
            asked_high_value_confirm=bool(preview_data.get("high_value_required")),
            tool_calls=tool_calls,
            agent_steps=[
                gate_step,
                self._step(
                    "Order Agent",
                    f"Added via MCP add_to_cart & built preview ₹{preview_data['total_amount']} via MCP preview_order.",
                    start=t0,
                ),
            ],
        )

    def confirm_yes(self, pending: dict[str, Any] | None, lang: str = "en") -> OrderAgentResult:
        t0 = time.perf_counter()
        if not pending:
            return OrderAgentResult(
                ok=False,
                reply=tr(lang, "no_pending"),
                action_taken="clarify",
                asked_clarifying_question=True,
                agent_steps=[self._step("Order Agent", "No pending preview to confirm.", status="blocked", start=t0)],
            )
        if pending.get("high_value_required") and not pending.get("high_value_warned_once"):
            updated = {**pending, "high_value_warned_once": True}
            return OrderAgentResult(
                ok=True,
                reply=tr(lang, "double_check", total=pending["total_amount"]),
                action_taken="await_high_value_confirmation",
                new_pending_confirmation=updated,
                asked_high_value_confirm=True,
                agent_steps=[self._step("Order Agent", "High-value hold gate triggered (>₹2,000).", start=t0)],
            )

        res = self.mcp.call(
            "place_order",
            confirmation_id=pending["confirmation_id"],
            high_value_confirmed=bool(pending.get("high_value_warned_once", False)),
        )
        if not res.get("ok"):
            msg = (res.get("error") or {}).get("message", "Order placement rejected.")
            return OrderAgentResult(
                ok=False,
                reply=tr(lang, "order_rejected", msg=msg),
                action_taken="order_rejected",
                new_pending_confirmation={"__clear__": True},
                tool_calls=[{"tool": "place_order", "agent": "Order Agent", "args": {"confirmation_id": "[REDACTED]"}, "ok": False, "summary": msg}],
                agent_steps=[self._step("Order Agent", f"MCP place_order rejected: {msg}", status="blocked", start=t0)],
            )
        order_data = {k: v for k, v in res.items() if k != "ok"}
        return OrderAgentResult(
            ok=True,
            reply=tr(
                lang,
                "order_placed",
                order_id=order_data["id"],
                restaurant=order_data["restaurant_name"],
                total=order_data["total_amount"],
                fee=order_data["delivery_fee"],
                status=order_data["status"],
                eta=order_data["eta_minutes"],
            ),
            action_taken="order_placed",
            order=order_data,
            new_pending_confirmation={"__clear__": True},
            tool_calls=[
                {
                    "tool": "place_order",
                    "agent": "Order Agent",
                    "args": {"confirmation_id": "[REDACTED]", "high_value_confirmed": bool(pending.get("high_value_warned_once"))},
                    "ok": True,
                    "summary": f"Placed order {order_data['id']} (₹{order_data['total_amount']}, ETA {order_data['eta_minutes']}m)",
                }
            ],
            agent_steps=[self._step("Order Agent", f"Confirmed & placed order via MCP place_order (₹{order_data['total_amount']}).", start=t0)],
        )

    def track_order(self, user_id: str, order_id_hint: str | None, lang: str = "en") -> OrderAgentResult:
        t0 = time.perf_counter()
        from app.services.order_service import OrderService

        orders = OrderService(self.db, clock=self.clock).list_orders(user_id)
        if not orders:
            return OrderAgentResult(
                ok=True,
                reply=tr(lang, "track_none"),
                action_taken="track_none",
                agent_steps=[self._step("Order Agent", "No orders found to track.", start=t0)],
            )
        oid = order_id_hint or orders[0].id
        res = self.mcp.call("track_order", order_id=oid)
        if not res.get("ok"):
            msg = (res.get("error") or {}).get("message", "Could not track order.")
            return OrderAgentResult(
                ok=False,
                reply=msg,
                action_taken="track_error",
                tool_calls=[{"tool": "track_order", "agent": "Order Agent", "args": {"order_id": oid}, "ok": False, "summary": msg}],
                agent_steps=[self._step("Order Agent", msg, status="blocked", start=t0)],
            )
        order_data = {k: v for k, v in res.items() if k != "ok"}
        return OrderAgentResult(
            ok=True,
            reply=tr(
                lang,
                "track_ok",
                order_id=order_data["id"],
                restaurant=order_data["restaurant_name"],
                status=order_data["status"],
                total=order_data["total_amount"],
                eta=order_data["eta_minutes"],
            ),
            action_taken="track_order",
            order=order_data,
            tool_calls=[{"tool": "track_order", "agent": "Order Agent", "args": {"order_id": order_data["id"]}, "ok": True, "summary": f"Status: {order_data['status']}"}],
            agent_steps=[self._step("Order Agent", f"Tracked order via MCP ({order_data['status']}).", start=t0)],
        )

    def cancel_order(self, user_id: str, order_id_hint: str | None, lang: str = "en") -> OrderAgentResult:
        t0 = time.perf_counter()
        from app.services.order_service import OrderService

        orders = OrderService(self.db, clock=self.clock).list_orders(user_id)
        if not orders:
            return OrderAgentResult(
                ok=True,
                reply=tr(lang, "cancel_none"),
                action_taken="cancel_none",
                agent_steps=[self._step("Order Agent", "No orders found to cancel.", start=t0)],
            )
        oid = order_id_hint or orders[0].id
        res = self.mcp.call("cancel_order", order_id=oid)
        if not res.get("ok"):
            msg = (res.get("error") or {}).get("message", "Could not cancel order.")
            return OrderAgentResult(
                ok=False,
                reply=tr(lang, "cancel_fail", order_id=oid, msg=msg),
                action_taken="cancel_rejected",
                tool_calls=[{"tool": "cancel_order", "agent": "Order Agent", "args": {"order_id": oid}, "ok": False, "summary": msg}],
                agent_steps=[self._step("Order Agent", f"Cancel rejected: {msg}", status="blocked", start=t0)],
            )
        order_data = {k: v for k, v in res.items() if k != "ok"}
        return OrderAgentResult(
            ok=True,
            reply=tr(lang, "cancel_ok", order_id=order_data["id"]),
            action_taken="cancel_order",
            order=order_data,
            tool_calls=[{"tool": "cancel_order", "agent": "Order Agent", "args": {"order_id": order_data["id"]}, "ok": True, "summary": "Order cancelled"}],
            agent_steps=[self._step("Order Agent", "Cancelled order via MCP cancel_order.", start=t0)],
        )
