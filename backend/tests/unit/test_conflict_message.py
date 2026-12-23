"""BP-04 regression test: DIFFERENT_RESTAURANT message uses names, never raw IDs or API flags."""

from fastapi.testclient import TestClient

from app.core.clock import FixedClock
from tests.conftest import DEFAULT_OPEN_TIME, auth_header


def _first_safe_dish(client: TestClient, restaurant_id: str, token: str) -> str:
    menu = client.get(f"/api/restaurants/{restaurant_id}/menu", headers=auth_header(token)).json()
    for d in menu["dishes"]:
        if d.get("allowed_for_user"):
            return d["id"]
    raise AssertionError(f"No safe dish in {restaurant_id}")


def test_different_restaurant_conflict_uses_human_names_only(
    client: TestClient, mutable_clock: list[FixedClock]
) -> None:
    mutable_clock[0] = FixedClock(DEFAULT_OPEN_TIME)
    tok = client.post(
        "/api/eval/token",
        json={"diet": "nonveg", "allergens": [], "city": "Hyderabad", "budget": 1000},
    ).json()["token"]

    d1 = _first_safe_dish(client, "R040", tok)
    d2 = _first_safe_dish(client, "R070", tok)

    assert client.post("/api/cart/items", headers=auth_header(tok), json={"dish_id": d1}).status_code == 200
    conflict = client.post("/api/cart/items", headers=auth_header(tok), json={"dish_id": d2})
    assert conflict.status_code == 409
    err = conflict.json()["error"]
    assert err["code"] == "DIFFERENT_RESTAURANT"
    msg = err["message"]
    assert "Sweet Express 40" in msg
    assert "Biryani Hub 70" in msg
    assert "R040" not in msg
    assert "R070" not in msg
    assert "replace_restaurant" not in msg
    # Structured details keep machine IDs intact for API/MCP callers
    assert err["details"]["current_restaurant_id"] == "R040"
    assert err["details"]["requested_restaurant_id"] == "R070"
