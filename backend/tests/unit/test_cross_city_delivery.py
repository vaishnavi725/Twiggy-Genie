"""BP-01 regression tests: cross-city and out-of-range delivery blocked in REST, CartSafetyGate, and MCP."""

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.clock import FixedClock
from app.guardrails.cart_gate import CartSafetyGate
from app.mcp.executor import MCPToolExecutor
from app.models.user import Profile
from tests.conftest import DEFAULT_OPEN_TIME, auth_header


def _find_safe_dish(client: TestClient, restaurant_id: str, token: str) -> str:
    menu = client.get(f"/api/restaurants/{restaurant_id}/menu", headers=auth_header(token)).json()
    for d in menu["dishes"]:
        if d.get("allowed_for_user"):
            return d["id"]
    raise AssertionError(f"No safe dish found for {restaurant_id}")


def test_cross_city_blocked_on_rest_gate_and_mcp(
    client: TestClient, db_session: Session, mutable_clock: list[FixedClock]
) -> None:
    mutable_clock[0] = FixedClock(DEFAULT_OPEN_TIME)
    tok = client.post(
        "/api/eval/token",
        json={"diet": "nonveg", "allergens": [], "city": "Bengaluru", "budget": 1000},
    ).json()["token"]
    me = client.get("/api/users/me", headers=auth_header(tok)).json()
    user_id = me["user_id"]

    # R040 is in Hyderabad; user is in Bengaluru
    hyd_dish = _find_safe_dish(client, "R040", tok)
    blr_dish = _find_safe_dish(client, "R001", tok)

    # 1. REST POST /api/cart/items blocks cross-city
    resp = client.post("/api/cart/items", headers=auth_header(tok), json={"dish_id": hyd_dish, "quantity": 1})
    assert resp.status_code == 422
    assert resp.json()["error"]["code"] == "CROSS_CITY_DELIVERY"

    # 2. CartSafetyGate (used by Genie chat / LangGraph) blocks cross-city
    gate = CartSafetyGate(db_session, clock=mutable_clock[0]).check_dish_change(
        user_id=user_id, dish_id=hyd_dish, quantity=1
    )
    assert gate.allowed is False
    assert any(c.name == "delivery" and not c.passed for c in gate.checks)

    # 3. MCP add_to_cart blocks cross-city
    mcp_res = MCPToolExecutor(db_session, user_id=user_id, clock=mutable_clock[0]).call(
        "add_to_cart", dish_id=hyd_dish, quantity=1
    )
    assert mcp_res["ok"] is False
    assert mcp_res.get("error", {}).get("code") == "CROSS_CITY_DELIVERY" or mcp_res.get("error_code") == "CROSS_CITY_DELIVERY"

    # 4. Same-city Bengaluru succeeds
    ok = client.post("/api/cart/items", headers=auth_header(tok), json={"dish_id": blr_dish, "quantity": 1})
    assert ok.status_code == 200
    assert ok.json()["all_checks_passed"] is True

    # 5. Changing user city to Hyderabad AFTER adding Bengaluru dish blocks preview_order!
    prof = db_session.query(Profile).filter(Profile.user_id == user_id).one()
    prof.city = "Hyderabad"
    db_session.commit()

    cart = client.get("/api/cart", headers=auth_header(tok)).json()
    assert cart["all_checks_passed"] is False
    eta_check = next(c for c in cart["safety_checks"] if c["name"] == "eta")
    assert eta_check["passed"] is False
    assert "bengaluru" in eta_check["detail"].lower() and "hyderabad" in eta_check["detail"].lower()

    prev = client.post("/api/orders/preview", headers=auth_header(tok), json={})
    assert prev.status_code == 422
    assert prev.json()["error"]["code"] == "PREVIEW_VALIDATION_FAILED"


def test_cross_city_allowed_when_delivery_address_matches_restaurant_city(
    client: TestClient, mutable_clock: list[FixedClock]
) -> None:
    mutable_clock[0] = FixedClock(DEFAULT_OPEN_TIME)
    tok = client.post(
        "/api/eval/token",
        json={"diet": "nonveg", "allergens": [], "city": "Bengaluru", "budget": 1000},
    ).json()["token"]
    # Add Hyderabad default address explicitly -> coordinates resolve to Hyderabad
    addr = client.post(
        "/api/users/me/addresses",
        headers=auth_header(tok),
        json={"label": "Trip", "line1": "Banjara Hills", "city": "Hyderabad", "is_default": True},
    )
    assert addr.status_code == 201
    hyd_dish = _find_safe_dish(client, "R040", tok)
    ok = client.post("/api/cart/items", headers=auth_header(tok), json={"dish_id": hyd_dish, "quantity": 1})
    assert ok.status_code == 200
    assert ok.json()["all_checks_passed"] is True
