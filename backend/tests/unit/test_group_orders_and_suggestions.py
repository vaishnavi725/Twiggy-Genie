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

    # Already-LOCKED group cannot be cancelled
    assert client.post(f"/api/group-orders/{code}/cancel", headers=h_hdr).status_code == 409


def test_group_order_host_safety_qty_cap_expiry_and_same_name_participants(
    client: TestClient, db_session: Session
) -> None:
    from datetime import timedelta, timezone
    from app.models.group_order import GroupOrder
    from sqlalchemy import select

    host_tok, host_uid = _eval_user(client, diet="veg", allergens=["peanut"], city="Bengaluru", budget=5000)
    friend_tok, friend_uid = _eval_user(client, diet="nonveg", allergens=[], city="Bengaluru", budget=5000)
    h_hdr = auth_header(host_tok)
    f_hdr = auth_header(friend_tok)

    # Give both users the exact same display name to verify participant_key isolation
    from app.models.user import User
    for uid in (host_uid, friend_uid):
        u = db_session.get(User, uid)
        assert u is not None
        u.full_name = "Priya"
    db_session.commit()

    grp = client.post("/api/group-orders", headers=h_hdr, json={"restaurant_id": "R001", "title": "Mixed"}).json()
    code = grp["share_code"]

    # Non-allergic friend can add D0001 (blank allergen = allowed for user with NO allergies)
    assert client.post(f"/api/group-orders/{code}/items", headers=f_hdr, json={"dish_id": "D0001", "quantity": 1}).status_code == 200
    # Allergic host adds safe dish D0003
    add_h = client.post(f"/api/group-orders/{code}/items", headers=h_hdr, json={"dish_id": "D0003", "quantity": 1})
    assert add_h.status_code == 200
    parts = add_h.json()["participants"]
    assert len(parts) == 2
    assert parts[0]["name"] == "Priya" and parts[1]["name"] == "Priya"
    assert parts[0]["participant_key"] != parts[1]["participant_key"]

    # Host CANNOT import a group containing D0001 (conflicts with host's peanut allergy),
    # and group MUST stay OPEN (not LOCKED) and host cart MUST remain empty!
    bad_imp = client.post(f"/api/group-orders/{code}/import-to-cart", headers=h_hdr)
    assert bad_imp.status_code == 422
    assert bad_imp.json()["error"]["code"] == "HOST_SAFETY_CONFLICT"
    assert client.get(f"/api/group-orders/{code}", headers=h_hdr).json()["status"] == "OPEN"
    assert client.get("/api/cart", headers=h_hdr).json()["item_count"] == 0

    # Remove D0001, then verify exceeding max_item_quantity (50) is rejected, NOT silently clamped
    d0001_item_id = [i["id"] for i in add_h.json()["items"] if i["dish_id"] == "D0001"][0]
    assert client.delete(f"/api/group-orders/{code}/items/{d0001_item_id}", headers=f_hdr).status_code == 200
    assert client.post(f"/api/group-orders/{code}/items", headers=h_hdr, json={"dish_id": "D0003", "quantity": 29}).status_code == 200
    assert client.post(f"/api/group-orders/{code}/items", headers=f_hdr, json={"dish_id": "D0003", "quantity": 25}).status_code == 200
    over_qty = client.post(f"/api/group-orders/{code}/import-to-cart", headers=h_hdr)
    assert over_qty.status_code == 422
    assert over_qty.json()["error"]["code"] == "INVALID_QUANTITY"
    assert client.get(f"/api/group-orders/{code}", headers=h_hdr).json()["status"] == "OPEN"

    # Expired group cannot be imported or edited
    g_row = db_session.execute(select(GroupOrder).where(GroupOrder.share_code == code)).scalar_one()
    from datetime import datetime
    g_row.expires_at = datetime.now(timezone.utc) - timedelta(minutes=5)
    db_session.commit()
    exp_imp = client.post(f"/api/group-orders/{code}/import-to-cart", headers=h_hdr)
    assert exp_imp.status_code == 422
    assert exp_imp.json()["error"]["code"] == "GROUP_EXPIRED"


def test_suggestions_cross_city_eta_invalid_weather_and_failure_cache(
    client: TestClient, db_session: Session, monkeypatch
) -> None:
    from app.services import suggestions_service

    tok, _ = _eval_user(client, diet="veg", allergens=["peanut"], city="Bengaluru", budget=500)
    hdr = auth_header(tok)

    # Save a Bengaluru default address
    addr_res = client.post(
        "/api/users/me/addresses",
        headers=hdr,
        json={"label": "Home", "line1": "MG Road", "city": "Bengaluru", "is_default": True},
    )
    assert addr_res.status_code in (200, 201)

    # Invalid weather param rejected cleanly with 422
    assert client.get("/api/suggestions?weather=snowy", headers=hdr).status_code == 422

    # Querying Mumbai must use Mumbai centroid (realistic ETA < 120 min, NOT ~2400 min from Bengaluru)
    mum = client.get("/api/suggestions?city=Mumbai&weather=clear&limit=4", headers=hdr)
    assert mum.status_code == 200
    for s in mum.json()["suggestions"]:
        assert s["eta_minutes"] < 120

    # Open-Meteo failure is negative-cached so a second call does not re-hit HTTP
    calls = {"n": 0}
    def boom(*args, **kwargs):
        calls["n"] += 1
        raise RuntimeError("network down")

    suggestions_service._weather_cache.clear()
    monkeypatch.setattr(suggestions_service.httpx, "get", boom)
    assert suggestions_service.fetch_city_weather("Pune") == (None, None, "unavailable")
    assert suggestions_service.fetch_city_weather("Pune") == (None, None, "unavailable")
    assert calls["n"] == 1

