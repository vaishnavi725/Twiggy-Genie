"""Exact cart-assertion tests for swap paneer, follow-up quantity guard, and checkout."""

from fastapi.testclient import TestClient

from tests.conftest import auth_header


def _find_paneer_swap_scenario(client: TestClient, hdr: dict[str, str]):
    """Find an open Bengaluru restaurant with a spicy paneer dish, an unrelated other dish,
    and a strictly lower-spice safe non-other dish."""
    rests = client.get("/api/restaurants?city=Bengaluru&open_only=true&page_size=20", headers=hdr).json()["items"]
    for r in rests:
        menu = client.get(f"/api/restaurants/{r['id']}/menu", headers=hdr).json()["dishes"]
        safe = [d for d in menu if d["allowed_for_user"]]
        paneer = next(
            (d for d in safe if "paneer" in d["name"].lower() and d["spice_level"] >= 2),
            None,
        )
        if not paneer:
            continue
        other = next((d for d in safe if d["id"] != paneer["id"] and "paneer" not in d["name"].lower()), None)
        if not other:
            continue
        milder = [
            d
            for d in safe
            if d["id"] not in (paneer["id"], other["id"]) and d["spice_level"] < paneer["spice_level"]
        ]
        if milder:
            return r, paneer, other, sorted(milder, key=lambda d: (d["spice_level"], -d["rating"], d["price"]))
    return None


def test_swap_paneer_replaces_only_paneer_keeps_qty_and_respects_budget(client: TestClient) -> None:
    tok = client.post(
        "/api/eval/token",
        json={"diet": "nonveg", "allergens": [], "city": "Bengaluru", "budget": 3000},
    ).json()["token"]
    hdr = auth_header(tok)

    scenario = _find_paneer_swap_scenario(client, hdr)
    assert scenario is not None, "Expected at least one open Bengaluru restaurant with paneer + milder + other dish"
    rest, paneer, other, milder = scenario
    best_milder = milder[0]

    # Put paneer FIRST with qty=2, and other SECOND with qty=1 (so paneer is NOT items[-1])
    assert client.post("/api/cart/items", headers=hdr, json={"dish_id": paneer["id"], "quantity": 2}).status_code == 200
    assert client.post("/api/cart/items", headers=hdr, json={"dish_id": other["id"], "quantity": 1}).status_code == 200

    res = client.post(
        "/api/chat",
        headers=hdr,
        json={"message": "swap the paneer for something less spicy"},
    ).json()
    assert res["action_taken"] == "cart_replaced"
    assert res["order"] is None

    cart = client.get("/api/cart", headers=hdr).json()
    by_id = {i["dish_id"]: i for i in cart["items"]}

    assert cart["restaurant_id"] == rest["id"]
    assert len(cart["items"]) == 2
    assert paneer["id"] not in by_id
    assert other["id"] in by_id and by_id[other["id"]]["quantity"] == 1
    assert best_milder["id"] in by_id
    swapped = by_id[best_milder["id"]]
    assert swapped["quantity"] == 2
    assert swapped["spice_level"] < paneer["spice_level"]
    assert swapped["diet_ok"] is True
    assert swapped["allergen_ok"] is True
    assert cart["total_amount"] <= 3000
    assert cart["item_count"] == 3


def test_swap_paneer_no_in_budget_option_asks_one_question_and_leaves_cart_unchanged(
    client: TestClient,
) -> None:
    tok = client.post(
        "/api/eval/token",
        json={"diet": "nonveg", "allergens": [], "city": "Bengaluru", "budget": 3000},
    ).json()["token"]
    hdr = auth_header(tok)

    scenario = _find_paneer_swap_scenario(client, hdr)
    assert scenario is not None
    _, paneer, other, _ = scenario

    assert client.post("/api/cart/items", headers=hdr, json={"dish_id": paneer["id"], "quantity": 2}).status_code == 200
    assert client.post("/api/cart/items", headers=hdr, json={"dish_id": other["id"], "quantity": 1}).status_code == 200

    before = client.get("/api/cart", headers=hdr).json()
    before_items = [(i["dish_id"], i["quantity"]) for i in before["items"]]

    # Force an impossibly low budget so NO lower-spice replacement fits budget
    res = client.post(
        "/api/chat",
        headers=hdr,
        json={"message": "swap the paneer for something less spicy under 100"},
    ).json()
    assert res["action_taken"] == "replace_none"
    assert res["asked_clarifying_question"] is True
    assert res["reply"].count("?") == 1
    assert res["order"] is None

    after = client.get("/api/cart", headers=hdr).json()
    after_items = [(i["dish_id"], i["quantity"]) for i in after["items"]]
    assert after_items == before_items
    assert after["subtotal"] == before["subtotal"]
    assert after["total_amount"] == before["total_amount"]


def test_swap_paneer_does_not_exceed_user_profile_budget(client: TestClient) -> None:
    # Find a scenario where the cheapest milder safe dish costs more than a tight user budget
    setup_tok = client.post(
        "/api/eval/token",
        json={"diet": "nonveg", "allergens": [], "city": "Bengaluru", "budget": 3000},
    ).json()["token"]
    scenario = _find_paneer_swap_scenario(client, auth_header(setup_tok))
    assert scenario is not None
    _, paneer, other, milder = scenario
    min_milder_total = min(d["price"] for d in milder) * 2 + other["price"] + 29
    # Pick a profile budget above the original cart? Even if profile budget is below min_milder_total:
    tight_budget = max(50, min_milder_total - 10)

    tok = client.post(
        "/api/eval/token",
        json={"diet": "nonveg", "allergens": [], "city": "Bengaluru", "budget": tight_budget},
    ).json()["token"]
    hdr = auth_header(tok)
    assert client.post("/api/cart/items", headers=hdr, json={"dish_id": paneer["id"], "quantity": 2}).status_code == 200
    assert client.post("/api/cart/items", headers=hdr, json={"dish_id": other["id"], "quantity": 1}).status_code == 200

    before = client.get("/api/cart", headers=hdr).json()
    res = client.post(
        "/api/chat",
        headers=hdr,
        json={"message": "swap the paneer for something less spicy"},
    ).json()
    assert res["action_taken"] == "replace_none"
    assert res["asked_clarifying_question"] is True
    after = client.get("/api/cart", headers=hdr).json()
    assert [(i["dish_id"], i["quantity"]) for i in after["items"]] == [
        (i["dish_id"], i["quantity"]) for i in before["items"]
    ]
    assert after["total_amount"] == before["total_amount"]


def test_followup_request_never_silently_increases_quantity(client: TestClient) -> None:
    # Case A: repeated spicy veg request keeps qty=1
    tok1 = client.post(
        "/api/eval/token",
        json={"diet": "veg", "allergens": ["peanut"], "city": "Bengaluru", "budget": 500},
    ).json()["token"]
    hdr1 = auth_header(tok1)
    t1 = client.post(
        "/api/chat",
        headers=hdr1,
        json={"message": "order something spicy under 300 that arrives in 30 minutes, no peanuts, I am vegetarian"},
    ).json()
    assert t1["action_taken"] == "preview_ready"
    first_cart = [(i["dish_id"], i["quantity"]) for i in t1["cart"]["items"]]
    assert len(first_cart) == 1 and first_cart[0][1] == 1

    t2 = client.post(
        "/api/chat",
        headers=hdr1,
        json={
            "conversation_id": t1["conversation_id"],
            "message": "order something spicy under 300 that arrives in 30 minutes, no peanuts, I am vegetarian",
        },
    ).json()
    assert t2["order"] is None
    assert [(i["dish_id"], i["quantity"]) for i in t2["cart"]["items"]] == first_cart
    assert t2["cart"]["item_count"] == 1

    # Case B: repeated "chicken biryani for two" keeps qty=2 (never jumps to 4!)
    tok2 = client.post(
        "/api/eval/token",
        json={"diet": "nonveg", "allergens": [], "city": "Mumbai", "budget": 2000},
    ).json()["token"]
    hdr2 = auth_header(tok2)
    b1 = client.post("/api/chat", headers=hdr2, json={"message": "chicken biryani for two"}).json()
    assert b1["cart"]["item_count"] == 2
    b1_cart = [(i["dish_id"], i["quantity"]) for i in b1["cart"]["items"]]

    b2 = client.post(
        "/api/chat",
        headers=hdr2,
        json={"conversation_id": b1["conversation_id"], "message": "chicken biryani for two"},
    ).json()
    assert b2["order"] is None
    assert [(i["dish_id"], i["quantity"]) for i in b2["cart"]["items"]] == b1_cart
    assert b2["cart"]["item_count"] == 2


def test_checkout_shows_preview_and_waits_for_yes(client: TestClient) -> None:
    tok = client.post(
        "/api/eval/token",
        json={"diet": "veg", "allergens": ["peanut"], "city": "Bengaluru", "budget": 500},
    ).json()["token"]
    hdr = auth_header(tok)

    # Empty cart checkout asks clarifying question
    empty = client.post("/api/chat", headers=hdr, json={"message": "checkout"}).json()
    assert empty["asked_clarifying_question"] is True
    assert empty["preview"] is None
    assert empty["order"] is None

    # Add a safe Bengaluru dish directly to cart
    assert client.post("/api/cart/items", headers=hdr, json={"dish_id": "D0003", "quantity": 1}).status_code == 200
    cid_turn = client.post("/api/chat", headers=hdr, json={"message": "show my cart"}).json()
    cid = cid_turn["conversation_id"]

    # "checkout" MUST show preview and wait for "yes" (no order created, qty unchanged)
    chk = client.post(
        "/api/chat",
        headers=hdr,
        json={"conversation_id": cid, "message": "checkout"},
    ).json()
    assert chk["action_taken"] == "preview_ready"
    assert chk["preview"] is not None
    assert chk["order"] is None
    assert "yes" in chk["reply"].lower()
    assert chk["cart"]["item_count"] == 1
    assert chk["cart"]["items"][0]["dish_id"] == "D0003"
    assert client.get("/api/orders", headers=hdr).json() == []

    # Explicit "yes" places the order matching the preview exactly
    yes = client.post(
        "/api/chat",
        headers=hdr,
        json={"conversation_id": cid, "message": "yes"},
    ).json()
    assert yes["action_taken"] == "order_placed"
    assert yes["order"] is not None
    assert yes["order"]["status"] == "PLACED"
    assert yes["order"]["total_amount"] == chk["preview"]["total_amount"]
    assert yes["order"]["items"][0]["dish_id"] == "D0003"
    assert yes["order"]["items"][0]["quantity"] == 1
