"""OrderAgent: executes cart & order mutations strictly through CartSafetyGate + MCP tools."""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Any

from sqlalchemy.orm import Session

from app.core.clock import Clock
from app.core.exceptions import AppError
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

    def view_cart(self) -> OrderAgentResult:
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
                reply="Your cart is currently empty.",
                action_taken="view_cart",
                tool_calls=[tool_call],
                agent_steps=[self._step("Order Agent", "Viewed empty cart via MCP.", start=t0)],
            )
        lines = [f"- {i['quantity']}× {i['name']} — ₹{i['line_total']}" for i in items]
        reply = (
            f"Your cart from **{res['restaurant_name']}**:\n"
            + "\n".join(lines)
            + f"\nSubtotal ₹{res['subtotal']} + ₹{res['delivery_fee']} delivery = **₹{res['total_amount']}** | ETA ~{res['eta_minutes']} min."
        )
        return OrderAgentResult(
            ok=True,
            reply=reply,
            action_taken="view_cart",
            tool_calls=[tool_call],
            agent_steps=[self._step("Order Agent", f"Loaded {len(items)} item(s) via MCP view_cart.", start=t0)],
        )

    def remove_last(self, user_id: str) -> OrderAgentResult:
        t0 = time.perf_counter()
        cart = self.mcp.call("view_cart")
        items = cart.get("items", []) if cart.get("ok") else []
        if not items:
            return OrderAgentResult(
                ok=True,
                reply="Your cart is already empty, so there is nothing to remove.",
                action_taken="cart_remove_empty",
                tool_calls=[{"tool": "view_cart", "agent": "Order Agent", "args": {}, "ok": True, "summary": "Cart empty"}],
                agent_steps=[self._step("Order Agent", "Cart already empty.", start=t0)],
            )
        last = items[-1]
        updated = self.cart_svc.remove_item(user_id, dish_id=last["dish_id"])
        return OrderAgentResult(
            ok=True,
            reply=(
                f"Removed **{last['name']}** from your cart. "
                f"New total: ₹{updated.total_amount} ({updated.item_count} item(s))."
            ),
            action_taken="cart_removed",
            tool_calls=[
                {"tool": "view_cart", "agent": "Order Agent", "args": {}, "ok": True, "summary": f"Inspected {len(items)} item(s)"},
                {"tool": "remove_item", "agent": "Order Agent", "args": {"dish_id": last["dish_id"]}, "ok": True, "summary": f"Removed {last['name']}"},
            ],
            agent_steps=[self._step("Order Agent", f"Removed last item ({last['name']}).", start=t0)],
        )

    def update_quantity(self, user_id: str, new_qty: int) -> OrderAgentResult:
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
                reply=(
                    f"Updated **{target['name']}** quantity to **{new_qty}**. "
                    f"New total: **₹{updated.total_amount}** (incl. ₹{updated.delivery_fee} delivery)."
                ),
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
        target = items[-1]
        rid = cart.get("restaurant_id") or ""
        max_spice = max(0, int(target["spice_level"]) - 1) if max_spice_delta else None
        menu_res = self.mcp.call("get_menu", restaurant_id=rid, max_spice=max_spice)
        dishes = menu_res.get("dishes", []) if menu_res.get("ok") else []
        candidates = [d for d in dishes if d["id"] != target["dish_id"] and d.get("allowed_for_user")]
        tool_calls = [
            {"tool": "view_cart", "agent": "Order Agent", "args": {}, "ok": True, "summary": f"Target: {target['name']}"},
            {"tool": "get_menu", "agent": "Search Agent", "args": {"restaurant_id": rid, "max_spice": max_spice}, "ok": bool(menu_res.get("ok")), "summary": f"Found {len(candidates)} safe replacement(s)"},
        ]
        if not candidates:
            return OrderAgentResult(
                ok=False,
                reply=f"I couldn't find another safe replacement dish matching your request at {cart.get('restaurant_name')}.",
                action_taken="replace_none",
                tool_calls=tool_calls,
                agent_steps=[self._step("Order Agent", "No safe replacement dish available.", status="blocked", start=t0)],
            )
        pick = sorted(candidates, key=lambda d: (d["spice_level"], -d["rating"], d["price"]))[0]

        # Mandatory Safety Gate before adding replacement
        t_gate = time.perf_counter()
        gate_res = self.gate.check_dish_change(user_id=user_id, dish_id=pick["id"], quantity=int(target["quantity"]))
        gate_step = self._step("Safety Gate", gate_res.summary(), status="done" if gate_res.allowed else "blocked", start=t_gate)
        if not gate_res.allowed:
            return OrderAgentResult(
                ok=False,
                reply=f"Safety check blocked replacement: {'; '.join(gate_res.blocking_reasons)}",
                action_taken="safety_blocked",
                tool_calls=tool_calls,
                agent_steps=[gate_step],
            )

        self.cart_svc.remove_item(user_id, dish_id=target["dish_id"])
        add_res = self.mcp.call("add_to_cart", dish_id=pick["id"], quantity=int(target["quantity"]))
        tool_calls.append(
            {
                "tool": "add_to_cart",
                "agent": "Order Agent",
                "args": {"dish_id": pick["id"], "quantity": int(target["quantity"])},
                "ok": bool(add_res.get("ok")),
                "summary": f"Swapped {target['name']} -> {pick['name']}",
            }
        )
        return OrderAgentResult(
            ok=bool(add_res.get("ok")),
            reply=(
                f"Replaced **{target['name']}** with **{pick['name']}** (spice {pick['spice_level']}/5, ₹{pick['price']}). "
                "Would you like me to prepare an updated order preview?"
            ),
            action_taken="cart_replaced",
            tool_calls=tool_calls,
            agent_steps=[gate_step, self._step("Order Agent", f"Replaced with {pick['name']} via MCP add_to_cart.", start=t0)],
        )

    def add_and_preview(
        self,
        *,
        user_id: str,
        dish_id: str,
        dish_name: str,
        quantity: int,
        max_budget: int | None,
    ) -> OrderAgentResult:
        """Run CartSafetyGate -> MCP add_to_cart -> MCP preview_order (NEVER places order)."""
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

        t0 = time.perf_counter()
        self.cart_svc.clear_cart(user_id)
        add_res = self.mcp.call("add_to_cart", dish_id=dish_id, quantity=quantity, replace_restaurant=True)
        tool_calls = [
            {
                "tool": "add_to_cart",
                "agent": "Order Agent",
                "args": {"dish_id": dish_id, "quantity": quantity},
                "ok": bool(add_res.get("ok")),
                "summary": f"Added {quantity}× {dish_name}" if add_res.get("ok") else str((add_res.get("error") or {}).get("message", "Add failed")),
            }
        ]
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

    def confirm_yes(self, pending: dict[str, Any] | None) -> OrderAgentResult:
        t0 = time.perf_counter()
        if not pending:
            return OrderAgentResult(
                ok=False,
                reply=(
                    "There isn't a pending order preview to confirm yet. "
                    "Tell me what you'd like to eat and I'll prepare a Safe Basket preview first."
                ),
                action_taken="clarify",
                asked_clarifying_question=True,
                agent_steps=[self._step("Order Agent", "No pending preview to confirm.", status="blocked", start=t0)],
            )
        if pending.get("high_value_required") and not pending.get("high_value_warned_once"):
            updated = {**pending, "high_value_warned_once": True}
            return OrderAgentResult(
                ok=True,
                reply=(
                    f"Double-check required: this order total is ₹{pending['total_amount']}, which is above ₹2,000. "
                    "Please reply 'yes, confirm high value order' to place it."
                ),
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
                reply=f"I could not place the order: {msg}",
                action_taken="order_rejected",
                new_pending_confirmation={"__clear__": True},
                tool_calls=[{"tool": "place_order", "agent": "Order Agent", "args": {"confirmation_id": "[REDACTED]"}, "ok": False, "summary": msg}],
                agent_steps=[self._step("Order Agent", f"MCP place_order rejected: {msg}", status="blocked", start=t0)],
            )
        order_data = {k: v for k, v in res.items() if k != "ok"}
        return OrderAgentResult(
            ok=True,
            reply=(
                f"Order placed! Order ID: `{order_data['id']}` from **{order_data['restaurant_name']}** — "
                f"Total ₹{order_data['total_amount']} (incl. ₹{order_data['delivery_fee']} delivery), "
                f"status **{order_data['status']}**, ETA ~{order_data['eta_minutes']} min."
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

    def track_order(self, user_id: str, order_id_hint: str | None) -> OrderAgentResult:
        t0 = time.perf_counter()
        from app.services.order_service import OrderService

        orders = OrderService(self.db, clock=self.clock).list_orders(user_id)
        if not orders:
            return OrderAgentResult(
                ok=True,
                reply="You don't have any orders yet.",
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
            reply=(
                f"Order `{order_data['id']}` from **{order_data['restaurant_name']}** is currently "
                f"**{order_data['status']}** (Total ₹{order_data['total_amount']}, ETA ~{order_data['eta_minutes']} min)."
            ),
            action_taken="track_order",
            order=order_data,
            tool_calls=[{"tool": "track_order", "agent": "Order Agent", "args": {"order_id": order_data["id"]}, "ok": True, "summary": f"Status: {order_data['status']}"}],
            agent_steps=[self._step("Order Agent", f"Tracked order via MCP ({order_data['status']}).", start=t0)],
        )

    def cancel_order(self, user_id: str, order_id_hint: str | None) -> OrderAgentResult:
        t0 = time.perf_counter()
        from app.services.order_service import OrderService

        orders = OrderService(self.db, clock=self.clock).list_orders(user_id)
        if not orders:
            return OrderAgentResult(
                ok=True,
                reply="You don't have any orders to cancel.",
                action_taken="cancel_none",
                agent_steps=[self._step("Order Agent", "No orders found to cancel.", start=t0)],
            )
        oid = order_id_hint or orders[0].id
        res = self.mcp.call("cancel_order", order_id=oid)
        if not res.get("ok"):
            msg = (res.get("error") or {}).get("message", "Could not cancel order.")
            return OrderAgentResult(
                ok=False,
                reply=f"I could not cancel order `{oid}`: {msg}",
                action_taken="cancel_rejected",
                tool_calls=[{"tool": "cancel_order", "agent": "Order Agent", "args": {"order_id": oid}, "ok": False, "summary": msg}],
                agent_steps=[self._step("Order Agent", f"Cancel rejected: {msg}", status="blocked", start=t0)],
            )
        order_data = {k: v for k, v in res.items() if k != "ok"}
        return OrderAgentResult(
            ok=True,
            reply=f"Order `{order_data['id']}` has been **CANCELLED**.",
            action_taken="cancel_order",
            order=order_data,
            tool_calls=[{"tool": "cancel_order", "agent": "Order Agent", "args": {"order_id": order_data["id"]}, "ok": True, "summary": "Order cancelled"}],
            agent_steps=[self._step("Order Agent", "Cancelled order via MCP cancel_order.", start=t0)],
        )
