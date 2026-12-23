"""Auth, profile, eval token exact contract, and cross-user isolation tests."""

from fastapi.testclient import TestClient

from tests.conftest import auth_header


def test_eval_token_exact_contract(client: TestClient) -> None:
    resp = client.post(
        "/api/eval/token",
        json={"diet": "veg", "allergens": ["peanuts"], "city": "Bangalore", "budget": 500},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert list(body.keys()) == ["token"]
    token = body["token"]

    me = client.get("/api/users/me", headers=auth_header(token))
    assert me.status_code == 200
    profile = me.json()
    assert profile["diet"] == "veg"
    assert profile["allergens"] == ["peanut"]  # normalized from "peanuts"
    assert profile["city"] == "Bengaluru"  # normalized from "Bangalore"
    assert profile["default_budget"] == 500
    assert profile["is_eval"] is True


def test_register_login_and_profile_update(client: TestClient) -> None:
    reg = client.post(
        "/api/auth/register",
        json={
            "email": "alice@example.com",
            "password": "StrongPassword123!",
            "full_name": "Alice",
            "city": "Bombay",
            "diet": "jain",
            "allergens": ["milk"],
            "default_budget": 600,
        },
    )
    assert reg.status_code == 201
    # Duplicate email rejected
    dup = client.post(
        "/api/auth/register",
        json={"email": "alice@example.com", "password": "StrongPassword123!"},
    )
    assert dup.status_code == 409

    # Wrong password rejected
    bad = client.post(
        "/api/auth/login", json={"email": "alice@example.com", "password": "wrong"}
    )
    assert bad.status_code == 401

    login = client.post(
        "/api/auth/login",
        json={"email": "alice@example.com", "password": "StrongPassword123!"},
    )
    assert login.status_code == 200
    token = login.json()["access_token"]

    me = client.get("/api/users/me", headers=auth_header(token)).json()
    assert me["city"] == "Mumbai"
    assert me["diet"] == "jain"
    assert me["allergens"] == ["dairy"]

    # Add address & verify cross-user cannot see it
    addr = client.post(
        "/api/users/me/addresses",
        headers=auth_header(token),
        json={"label": "Home", "line1": "12 MG Road", "city": "Mumbai"},
    )
    assert addr.status_code == 201
    addr_id = addr.json()["id"]

    other = client.post("/api/eval/token", json={"diet": "nonveg", "allergens": [], "city": "Mumbai"}).json()["token"]
    other_addrs = client.get("/api/users/me/addresses", headers=auth_header(other)).json()
    assert other_addrs == []
    del_resp = client.delete(f"/api/users/me/addresses/{addr_id}", headers=auth_header(other))
    assert del_resp.status_code == 404


def test_missing_and_invalid_token_rejected(client: TestClient) -> None:
    assert client.get("/api/users/me").status_code == 401
    assert client.get("/api/cart", headers=auth_header("not-a-valid-jwt")).status_code == 401
