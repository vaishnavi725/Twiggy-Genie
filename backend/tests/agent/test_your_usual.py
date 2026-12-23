"""Step 7 tests: 'your usual' reorders past favorite with full safety re-validation and preview only."""

from fastapi.testclient import TestClient

from tests.conftest import auth_header


def test_your_usual_asks_when_user_has_no_past_orders(client: TestClient) -> None:
    tok = client.post(
        "/api/eval/token",
        json={"diet": "veg", "allergens": ["peanut"], "city": "Bengaluru", "budget": 500},
    ).json()["token"]
    r = client.post("/api/chat", headers=auth_header(tok), json={"message": "order my usual"}).json()
    assert r["asked_clarifying_question"] is True
    assert r["order"] is None
    assert r["cart"]["item_count"] == 0


def test_your_usual_revalidates_safety_and_previews_without_auto_placing(client: TestClient) -> None:
    tok = client.post(
        "/api/eval/token",
        json={"diet": "veg", "allergens": ["peanut"], "city": "Bengaluru", "budget": 500},
    ).json()["token"]
    hdr = auth_header(tok)

    # Create a real past order (D0003 Rava Upma at R001)
    assert client.post("/api/cart/items", headers=hdr, json={"dish_id": "D0003", "quantity": 1}).status_code == 200
    prev = client.post("/api/orders/preview", headers=hdr, json={}).json()
    placed = client.post("/api/orders", headers=hdr, json={"confirmation_id": prev["confirmation_id"]})
    assert placed.status_code == 201

    # Ask for "your usual" -> MUST preview only (no 2nd order auto-placed!)
    r = client.post("/api/chat", headers=hdr, json={"message": "get me my usual"}).json()
    assert r["action_taken"] == "preview_ready"
    assert r["order"] is None
    assert r["preview"] is not None
    assert "Rava Upma" in r["reply"]
    assert len(client.get("/api/orders", headers=hdr).json()) == 1
