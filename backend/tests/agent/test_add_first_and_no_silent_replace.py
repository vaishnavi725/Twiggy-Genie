"""Step 1 tests: 'add the first one' picks from last shown list & never silently replaces cart."""

from fastapi.testclient import TestClient

from tests.conftest import auth_header


def test_add_first_one_without_prior_list_asks_instead_of_guessing(client: TestClient) -> None:
    tok = client.post(
        "/api/eval/token",
        json={"diet": "veg", "allergens": ["peanut"], "city": "Bengaluru", "budget": 500},
    ).json()["token"]
    r = client.post("/api/chat", headers=auth_header(tok), json={"message": "add the first one"}).json()
    assert r["asked_clarifying_question"] is True
    assert r["cart"]["item_count"] == 0
    assert r["order"] is None


def test_add_first_one_picks_from_last_shown_list_and_never_silently_replaces_other_restaurant(
    client: TestClient,
) -> None:
    tok = client.post(
        "/api/eval/token",
        json={"diet": "nonveg", "allergens": [], "city": "Bengaluru", "budget": 1000},
    ).json()["token"]
    hdr = auth_header(tok)

    # Turn 1: get a shown list of safe recommendations in Bengaluru
    t1 = client.post(
        "/api/chat",
        headers=hdr,
        json={"message": "spicy biryani under 600"},
    ).json()
    assert t1["recommendations"], "Expected shown recommendations"
    first_rec = t1["recommendations"][0]
    cid = t1["conversation_id"]

    # Put an item from a DIFFERENT Bengaluru restaurant into the cart first
    other_rests = client.get("/api/restaurants?city=Bengaluru&open_only=true&page_size=20", headers=hdr).json()["items"]
    other_rest = next(r for r in other_rests if r["id"] != first_rec["restaurant_id"])
    other_menu = client.get(f"/api/restaurants/{other_rest['id']}/menu", headers=hdr).json()["dishes"]
    other_dish = next(d for d in other_menu if d["allowed_for_user"])

    client.delete("/api/cart", headers=hdr)
    assert client.post("/api/cart/items", headers=hdr, json={"dish_id": other_dish["id"], "quantity": 1}).status_code == 200

    # Turn 2: "add the first one" -> MUST NOT silently wipe/replace the other restaurant's cart!
    t2 = client.post(
        "/api/chat",
        headers=hdr,
        json={"conversation_id": cid, "message": "add the first one"},
    ).json()
    assert t2["action_taken"] == "confirm_replace_cart_needed"
    assert t2["asked_clarifying_question"] is True
    # Original cart MUST remain completely intact!
    cart_after_refusal = client.get("/api/cart", headers=hdr).json()
    assert cart_after_refusal["restaurant_id"] == other_rest["id"]
    assert cart_after_refusal["items"][0]["dish_id"] == other_dish["id"]
    assert t2["order"] is None

    # Turn 3: Explicit confirmation -> replaces cart and prepares preview (still no order placed!)
    t3 = client.post(
        "/api/chat",
        headers=hdr,
        json={"conversation_id": cid, "message": "yes, replace cart"},
    ).json()
    assert t3["action_taken"] == "preview_ready"
    assert t3["order"] is None
    cart_after_confirm = client.get("/api/cart", headers=hdr).json()
    assert cart_after_confirm["restaurant_id"] == first_rec["restaurant_id"]
    assert cart_after_confirm["items"][0]["dish_id"] == first_rec["dish_id"]


def test_add_first_one_already_in_cart_does_not_add_again_and_asks(client: TestClient) -> None:
    tok = client.post(
        "/api/eval/token",
        json={"diet": "nonveg", "allergens": [], "city": "Bengaluru", "budget": 1500},
    ).json()["token"]
    hdr = auth_header(tok)
    t1 = client.post("/api/chat", headers=hdr, json={"message": "south indian under 600"}).json()
    assert t1["recommendations"]
    first_rec = t1["recommendations"][0]
    cid = t1["conversation_id"]
    before_cart = client.get("/api/cart", headers=hdr).json()
    assert [(i["dish_id"], i["quantity"]) for i in before_cart["items"]] == [(first_rec["dish_id"], 1)]

    # "add the first one" for a dish already in cart -> must NOT add again, must say it's already there and ask
    t2 = client.post(
        "/api/chat",
        headers=hdr,
        json={"conversation_id": cid, "message": "add the first one"},
    ).json()
    assert t2["action_taken"] == "already_in_cart"
    assert t2["asked_clarifying_question"] is True
    assert t2["order"] is None
    assert "already in your cart" in t2["reply"].lower()
    assert "one more" in t2["reply"].lower()
    assert t2["reply"].count("?") == 1

    after_cart = client.get("/api/cart", headers=hdr).json()
    assert after_cart["restaurant_id"] == first_rec["restaurant_id"]
    assert [(i["dish_id"], i["quantity"]) for i in after_cart["items"]] == [(first_rec["dish_id"], 1)]
    assert after_cart["item_count"] == 1
    assert after_cart["total_amount"] == before_cart["total_amount"]
