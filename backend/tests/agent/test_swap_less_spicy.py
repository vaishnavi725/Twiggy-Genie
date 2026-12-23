"""Step 2 tests: 'swap X for something less spicy' replaces only X with strictly lower spice or asks."""

from fastapi.testclient import TestClient

from tests.conftest import auth_header


def test_swap_x_replaces_only_x_with_strictly_lower_spice(client: TestClient) -> None:
    tok = client.post(
        "/api/eval/token",
        json={"diet": "nonveg", "allergens": [], "city": "Bengaluru", "budget": 2000},
    ).json()["token"]
    hdr = auth_header(tok)

    # Pick a Bengaluru open restaurant with >=2 distinct dishes where one has spice >= 2 and another has strictly lower spice
    rests = client.get("/api/restaurants?city=Bengaluru&open_only=true&page_size=20", headers=hdr).json()["items"]
    chosen = None
    for r in rests:
        menu = client.get(f"/api/restaurants/{r['id']}/menu", headers=hdr).json()["dishes"]
        spicy = next((d for d in menu if d["allowed_for_user"] and d["spice_level"] >= 3), None)
        if not spicy:
            continue
        other = next((d for d in menu if d["allowed_for_user"] and d["id"] != spicy["id"] and d["name"] != spicy["name"]), None)
        milder = next((d for d in menu if d["allowed_for_user"] and d["id"] != spicy["id"] and d["id"] != (other["id"] if other else "") and d["spice_level"] < spicy["spice_level"]), None)
        if other and milder:
            chosen = (r, spicy, other, milder)
            break
    assert chosen is not None
    _, spicy, other, _ = chosen

    # Add spicy FIRST and other SECOND (so `items[-1]` is `other`, NOT `spicy`!)
    assert client.post("/api/cart/items", headers=hdr, json={"dish_id": spicy["id"], "quantity": 1}).status_code == 200
    assert client.post("/api/cart/items", headers=hdr, json={"dish_id": other["id"], "quantity": 1}).status_code == 200

    # Ask to swap `spicy` specifically for something less spicy
    swap = client.post(
        "/api/chat",
        headers=hdr,
        json={"message": f"swap {spicy['name']} for something less spicy"},
    ).json()
    assert swap["action_taken"] == "cart_replaced"
    cart = client.get("/api/cart", headers=hdr).json()
    ids = {i["dish_id"] for i in cart["items"]}
    # `other` MUST still be untouched, `spicy` MUST be gone, replacement MUST be strictly lower spice!
    assert other["id"] in ids
    assert spicy["id"] not in ids
    replacement = next(i for i in cart["items"] if i["dish_id"] != other["id"])
    assert replacement["spice_level"] < spicy["spice_level"]


def test_swap_x_asks_when_no_lower_spice_option_or_not_in_cart(client: TestClient) -> None:
    tok = client.post(
        "/api/eval/token",
        json={"diet": "nonveg", "allergens": [], "city": "Bengaluru", "budget": 2000},
    ).json()["token"]
    hdr = auth_header(tok)

    # Pick lowest-spice dish in R001
    menu = client.get("/api/restaurants/R001/menu", headers=hdr).json()["dishes"]
    min_spice = min(d["spice_level"] for d in menu if d["allowed_for_user"])
    mildest = next(d for d in menu if d["allowed_for_user"] and d["spice_level"] == min_spice)

    assert client.post("/api/cart/items", headers=hdr, json={"dish_id": mildest["id"], "quantity": 1}).status_code == 200

    # Case A: missing target in cart -> asks, leaves cart untouched
    miss = client.post(
        "/api/chat",
        headers=hdr,
        json={"message": "swap nonexistentsoup for something less spicy"},
    ).json()
    assert miss["asked_clarifying_question"] is True
    assert client.get("/api/cart", headers=hdr).json()["items"][0]["dish_id"] == mildest["id"]

    # Case B: no strictly lower-spice dish -> asks/explains, leaves cart untouched
    none_milder = client.post(
        "/api/chat",
        headers=hdr,
        json={"message": f"swap {mildest['name']} for something less spicy"},
    ).json()
    assert none_milder["action_taken"] == "replace_none"
    assert none_milder["asked_clarifying_question"] is True
    assert client.get("/api/cart", headers=hdr).json()["items"][0]["dish_id"] == mildest["id"]
