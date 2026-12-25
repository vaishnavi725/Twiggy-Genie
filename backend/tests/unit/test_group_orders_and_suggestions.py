"""Tests for Bonus features: Group Orders (shared link) and Time-of-Day/Weather Suggestions."""

from datetime import datetime

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.clock import IST, FixedClock
from app.core.security import decode_access_token
from app.services.suggestions_service import SuggestionsService
from tests.conftest import auth_header


def _eval_user(client: TestClient, *, diet: str, allergens: list[str], city: str = "Bengaluru", budget: int = 1000) -> tuple[str, str]:
    tok = client.post(
        "/api/eval/token",
        json={"diet": diet, "allergens": allergens, "city": city, "budget": budget},
    ).json()["token"]
    return tok, str(decode_access_token(tok)["sub"])


def test_time_of_day_and_weather_suggestions_respect_hard_safety(client: TestClient, db_session: Session) -> None:
    _, uid = _eval_user(client, diet="veg", allergens=["peanut"], city="Bengaluru", budget=500)

    expected_slots = [
        (8, "breakfast", "Morning Breakfast"),
        (13, "lunch", "Midday Lunch"),
        (17, "snacks", "Evening Snacks"),
        (20, "dinner", "Dinner Cravings"),
        (23, "late_night", "Late-Night Bites"),
    ]
    for hour, dp_id, dp_label in expected_slots:
        svc = SuggestionsService(db_session, clock=FixedClock(datetime(2026, 12, 22, hour, 15, tzinfo=IST)))
        res = svc.get_suggestions(uid, weather="clear", limit=6, fetch_live_weather=False)
        assert res["daypart"] == dp_id
        assert res["daypart_label"] == dp_label
        assert res["weather_condition"] == "clear"
        assert res["weather_source"] == "user_selected"
        for item in res["suggestions"]:
            assert item["veg_type"] == "veg"
            assert item["estimated_total"] <= 500

    # Weather boost via API
    tok, _ = _eval_user(client, diet="veg", allergens=["peanut"], city="Bengaluru", budget=500)
    hdr = auth_header(tok)
    rainy = client.get("/api/suggestions?city=Bengaluru&weather=rainy&limit=4", headers=hdr)
    assert rainy.status_code == 200
    body = rainy.json()
    assert body["weather_condition"] == "rainy"
    assert "rainy" in body["headline"].lower()
    for item in body["suggestions"]:
        assert item["veg_type"] == "veg"
        assert item["estimated_total"] <= 500


def test_group_orders_shared_link_safety_and_host_controls(client: TestClient) -> None:
    # Unauthenticated access rejected
    assert client.get("/api/group-orders").status_code == 401
    assert client.post("/api/group-orders", json={"restaurant_id": "R001"}).status_code == 401

    host_tok, _ = _eval_user(client, diet="veg", allergens=["peanut"], city="Bengaluru", budget=1500)
    friend_tok, _ = _eval_user(client, diet="nonveg", allergens=[], city="Bengaluru", budget=1500)
    h_hdr = auth_header(host_tok)
    f_hdr = auth_header(friend_tok)

    # Permanently closed restaurant rejected
    closed = client.post("/api/group-orders", headers=h_hdr, json={"restaurant_id": "R013", "title": "Closed"})
    assert closed.status_code == 422

    # Host creates group order for R001
    created = client.post("/api/group-orders", headers=h_hdr, json={"restaurant_id": "R001", "title": "Team Lunch"})
    assert created.status_code == 201
    grp = created.json()
    code = grp["share_code"]
    assert grp["share_path"] == f"/group/{code}"
    assert grp["is_host"] is True
    assert grp["status"] == "OPEN"

    # Host (peanut allergy) CANNOT add D0001 (blank = UNKNOWN allergen)
    bad = client.post(f"/api/group-orders/{code}/items", headers=h_hdr, json={"dish_id": "D0001", "quantity": 1})
    assert bad.status_code == 422
    assert bad.json()["error"]["code"] == "ALLERGEN_UNKNOWN"

    # Host adds safe veg dish D0003
    add_h = client.post(f"/api/group-orders/{code}/items", headers=h_hdr, json={"dish_id": "D0003", "quantity": 1})
    assert add_h.status_code == 200
    host_item_id = add_h.json()["items"][0]["id"]

    # Friend opens shared link and adds their own item (R001 safe dish)
    view_f = client.get(f"/api/group-orders/{code}", headers=f_hdr)
    assert view_f.status_code == 200
    assert view_f.json()["is_host"] is False
    add_f = client.post(f"/api/group-orders/{code}/items", headers=f_hdr, json={"dish_id": "D0003", "quantity": 2})
    assert add_f.status_code == 200
    assert add_f.json()["item_count"] == 3

    # Friend CANNOT remove host's item, import to cart, or cancel group order
    assert client.delete(f"/api/group-orders/{code}/items/{host_item_id}", headers=f_hdr).status_code == 403
    assert client.post(f"/api/group-orders/{code}/import-to-cart", headers=f_hdr).status_code == 403
    assert client.post(f"/api/group-orders/{code}/cancel", headers=f_hdr).status_code == 403

    # Host imports aggregated items to cart (total qty = 1 + 2 = 3; NO order auto-placed!)
    imp = client.post(f"/api/group-orders/{code}/import-to-cart", headers=h_hdr)
    assert imp.status_code == 200
    assert imp.json()["group"]["status"] == "LOCKED"
    assert imp.json()["cart"]["restaurant_id"] == "R001"
    assert imp.json()["cart"]["item_count"] == 3
    assert client.get("/api/orders", headers=h_hdr).json() == []
