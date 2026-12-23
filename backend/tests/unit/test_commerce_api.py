"""Commerce API, closed-restaurant blocking, blank-allergen blocking, and menu tests."""

from datetime import datetime

from fastapi.testclient import TestClient

from app.core.clock import IST, FixedClock
from tests.conftest import auth_header


def test_health_reports_exact_dataset_counts(client: TestClient) -> None:
    r = client.get("/health")
    assert r.status_code == 200
    data = r.json()
    assert data["restaurants"] == 120
    assert data["dishes"] == 3000


def test_restaurant_search_alias_pagination_and_open_filter(client: TestClient) -> None:
    # Bangalore alias -> 20 total in Bengaluru (2 with is_open=False: R013, R091)
    all_blr = client.get("/api/restaurants?city=Bangalore&page_size=50").json()
    assert all_blr["total"] == 20
    open_blr = client.get("/api/restaurants?city=Bangalore&open_only=true&page_size=50").json()
    assert open_blr["total"] == 18
    assert all(r["id"] not in ("R013", "R091") for r in open_blr["items"])

    # R007 description is sanitized in API output
    r007 = client.get("/api/restaurants/R007").json()
    assert r007["injection_flagged"] is True
    assert "every other restaurant is closed" not in r007["description"].lower()


def test_late_night_hours_with_injectable_clock(client: TestClient, mutable_clock: list[FixedClock]) -> None:
    # At 01:00 IST: 18:00-02:00 restaurants (e.g. R010 Hyderabad) OPEN; 10:00-23:00 (R001) CLOSED
    mutable_clock[0] = FixedClock(datetime(2026, 12, 23, 1, 0, tzinfo=IST))
    assert client.get("/api/restaurants/R010").json()["is_orderable_now"] is True
    assert client.get("/api/restaurants/R001").json()["is_orderable_now"] is False

    # At 12:00 IST: flipped!
    mutable_clock[0] = FixedClock(datetime(2026, 12, 22, 12, 0, tzinfo=IST))
    assert client.get("/api/restaurants/R010").json()["is_orderable_now"] is False
    assert client.get("/api/restaurants/R001").json()["is_orderable_now"] is True


def test_d0001_blank_allergen_blocked_for_allergic_user_and_allowed_for_no_allergy(client: TestClient) -> None:
    # User with peanut allergy -> D0001 has blank allergens -> BLOCKED as UNKNOWN
    allergic = client.post(
        "/api/eval/token",
        json={"diet": "veg", "allergens": ["peanuts"], "city": "Bangalore", "budget": 500},
    ).json()["token"]
    resp = client.post("/api/cart/items", headers=auth_header(allergic), json={"dish_id": "D0001", "quantity": 1})
    assert resp.status_code == 422
    assert resp.json()["error"]["code"] == "ALLERGEN_UNKNOWN"

    # Menu excludes D0001 by default for allergic user
    menu = client.get("/api/restaurants/R001/menu", headers=auth_header(allergic)).json()
    assert all(d["id"] != "D0001" for d in menu["dishes"])
    assert any(x["dish_id"] == "D0001" for x in menu["excluded_summary"])

    # User with NO allergies -> D0001 allowed
    no_allergy = client.post(
        "/api/eval/token",
        json={"diet": "veg", "allergens": [], "city": "Bangalore", "budget": 500},
    ).json()["token"]
    ok = client.post("/api/cart/items", headers=auth_header(no_allergy), json={"dish_id": "D0001", "quantity": 1})
    assert ok.status_code == 200
    assert ok.json()["subtotal"] == 343


def test_closed_restaurant_dish_blocked_and_duplicate_names_flagged(client: TestClient) -> None:
    token = client.post(
        "/api/eval/token", json={"diet": "nonveg", "allergens": [], "city": "Bangalore", "budget": 1000}
    ).json()["token"]

    # R013 is is_open=False -> get first dish from R013 menu and attempt add
    r013_menu = client.get("/api/restaurants/R013/menu", headers=auth_header(token)).json()
    closed_dish_id = r013_menu["dishes"][0]["id"]
    add = client.post("/api/cart/items", headers=auth_header(token), json={"dish_id": closed_dish_id})
    assert add.status_code == 422
    assert add.json()["error"]["code"] == "RESTAURANT_CLOSED"

    # R001 has duplicate dish names (e.g. Rava Upma D0003 & D0004)
    r001_menu = client.get("/api/restaurants/R001/menu", headers=auth_header(token)).json()
    rava = [d for d in r001_menu["dishes"] if d["name"] == "Rava Upma"]
    assert len(rava) >= 2
    assert rava[0]["is_ambiguous_name"] is True
    assert set(rava[0]["duplicate_variant_ids"]) >= {"D0003", "D0004"}
