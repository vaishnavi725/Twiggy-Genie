"""End-to-end test: sign up -> add address -> add cart/order -> logout -> login -> isolation."""

from fastapi.testclient import TestClient

from tests.conftest import auth_header


def test_signup_address_logout_login_and_user_isolation(client: TestClient) -> None:
    # 1. Existing user places an order and adds a cart item
    other = client.post(
        "/api/auth/register",
        json={
            "email": "existing.user@example.com",
            "password": "StrongPassword1!",
            "full_name": "Existing User",
            "city": "Bengaluru",
            "diet": "veg",
            "allergens": ["peanut"],
            "default_budget": 1000,
        },
    )
    assert other.status_code == 201
    other_hdr = auth_header(other.json()["access_token"])
    assert client.post("/api/cart/items", headers=other_hdr, json={"dish_id": "D0003", "quantity": 1}).status_code == 200
    other_prev = client.post("/api/orders/preview", headers=other_hdr, json={}).json()
    other_order = client.post("/api/orders", headers=other_hdr, json={"confirmation_id": other_prev["confirmation_id"]})
    assert other_order.status_code == 201
    other_order_id = other_order.json()["id"]
    assert client.post("/api/cart/items", headers=other_hdr, json={"dish_id": "D0003", "quantity": 2}).status_code == 200

    # 2. New user signs up
    reg = client.post(
        "/api/auth/register",
        json={
            "email": "fresh.signup@example.com",
            "password": "StrongPassword2!",
            "full_name": "Fresh Signup",
            "city": "Bengaluru",
            "diet": "veg",
            "allergens": [],
            "default_budget": 800,
        },
    )
    assert reg.status_code == 201
    dup = client.post(
        "/api/auth/register",
        json={
            "email": "fresh.signup@example.com",
            "password": "StrongPassword2!",
            "full_name": "Duplicate",
            "city": "Bengaluru",
            "diet": "veg",
            "allergens": [],
            "default_budget": 800,
        },
    )
    assert dup.status_code == 409

    tok1 = reg.json()["access_token"]
    h1 = auth_header(tok1)

    # New user starts with EMPTY cart and ZERO orders (isolated from existing user)
    assert client.get("/api/cart", headers=h1).json()["item_count"] == 0
    assert client.get("/api/orders", headers=h1).json() == []
    assert client.get(f"/api/orders/{other_order_id}", headers=h1).status_code == 403

    # 3. New user adds a delivery address in Profile & adds own cart item
    addr = client.post(
        "/api/users/me/addresses",
        headers=h1,
        json={"label": "Home", "line1": "12 MG Road", "city": "Bengaluru", "is_default": True},
    )
    assert addr.status_code == 201
    assert len(client.get("/api/users/me/addresses", headers=h1).json()) == 1
    assert client.post("/api/cart/items", headers=h1, json={"dish_id": "D0003", "quantity": 1}).status_code == 200

    # 4. Log out (discard token) and log in again with email/password
    login = client.post(
        "/api/auth/login",
        json={"email": "fresh.signup@example.com", "password": "StrongPassword2!"},
    )
    assert login.status_code == 200
    h2 = auth_header(login.json()["access_token"])

    # Sees ONLY their own saved address, own cart item (qty 1, not existing user's qty 2), and 0 orders
    me = client.get("/api/users/me", headers=h2).json()
    assert me["email"] == "fresh.signup@example.com"
    assert me["full_name"] == "Fresh Signup"
    assert client.get("/api/users/me/addresses", headers=h2).json()[0]["line1"] == "12 MG Road"
    cart2 = client.get("/api/cart", headers=h2).json()
    assert cart2["item_count"] == 1
    assert cart2["items"][0]["dish_id"] == "D0003"
    assert client.get("/api/orders", headers=h2).json() == []
    assert client.get(f"/api/orders/{other_order_id}", headers=h2).status_code == 403
