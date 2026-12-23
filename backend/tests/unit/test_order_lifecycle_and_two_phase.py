"""Two-phase ordering, confirmation replay/expiry/cart-change, high-value, and lifecycle tests."""

from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.clock import IST, FixedClock
from app.models.commerce import OrderConfirmation
from app.services.order_service import OrderService
from tests.conftest import auth_header


def _setup_cart(client: TestClient, *, budget: int = 1000, dish_id: str = "D0003", qty: int = 1) -> str:
    token = client.post(
        "/api/eval/token",
        json={"diet": "jain", "allergens": [], "city": "Bengaluru", "budget": budget},
    ).json()["token"]
    r = client.post("/api/cart/items", headers=auth_header(token), json={"dish_id": dish_id, "quantity": qty})
    assert r.status_code == 200
    return token


def test_two_phase_happy_path_and_replay_protection(client: TestClient) -> None:
    token = _setup_cart(client, budget=1000, dish_id="D0003", qty=1)
    preview = client.post("/api/orders/preview", headers=auth_header(token), json={})
    assert preview.status_code == 200
    p = preview.json()
    assert p["all_checks_passed"] is True
    assert p["delivery_fee"] == 29
    assert p["total_amount"] == p["subtotal"] + 29
    cfm = p["confirmation_id"]

    # Place with valid confirmation + idempotency key
    placed = client.post(
        "/api/orders",
        headers={**auth_header(token), "Idempotency-Key": "idem-1"},
        json={"confirmation_id": cfm},
    )
    assert placed.status_code == 201
    order = placed.json()
    assert order["status"] == "PLACED"
    order_id = order["id"]

    # Same idempotency key safely returns same order
    retry = client.post(
        "/api/orders",
        headers={**auth_header(token), "Idempotency-Key": "idem-1"},
        json={"confirmation_id": cfm},
    )
    assert retry.status_code == 201
    assert retry.json()["id"] == order_id

    # Reusing confirmation WITHOUT idempotency key fails (replay protection)
    replay = client.post("/api/orders", headers=auth_header(token), json={"confirmation_id": cfm})
    assert replay.status_code == 409
    assert replay.json()["error"]["code"] == "CONFIRMATION_ALREADY_USED"


def test_cross_user_invalid_expired_and_cart_changed_confirmations(
    client: TestClient, db_session: Session, mutable_clock: list[FixedClock]
) -> None:
    token_a = _setup_cart(client, budget=2000, dish_id="D0003", qty=1)
    token_b = client.post(
        "/api/eval/token", json={"diet": "nonveg", "allergens": [], "city": "Bengaluru"}
    ).json()["token"]

    cfm = client.post("/api/orders/preview", headers=auth_header(token_a), json={}).json()["confirmation_id"]

    # Cross-user confirmation theft rejected
    stolen = client.post("/api/orders", headers=auth_header(token_b), json={"confirmation_id": cfm})
    assert stolen.status_code == 403

    # Invalid confirmation rejected
    invalid = client.post("/api/orders", headers=auth_header(token_a), json={"confirmation_id": "cfm_fake_12345"})
    assert invalid.status_code == 422

    # Mutate cart after preview -> CART_CHANGED
    client.patch("/api/cart/items/D0003", headers=auth_header(token_a), json={"quantity": 2})
    changed = client.post("/api/orders", headers=auth_header(token_a), json={"confirmation_id": cfm})
    assert changed.status_code == 409
    assert changed.json()["error"]["code"] == "CART_CHANGED"

    # Re-preview then expire in DB -> CONFIRMATION_EXPIRED
    cfm2 = client.post("/api/orders/preview", headers=auth_header(token_a), json={}).json()["confirmation_id"]
    row = db_session.scalar(select(OrderConfirmation).where(OrderConfirmation.token == cfm2))
    assert row is not None
    row.expires_at = datetime.now(timezone.utc) - timedelta(seconds=10)
    db_session.commit()
    expired = client.post("/api/orders", headers=auth_header(token_a), json={"confirmation_id": cfm2})
    assert expired.status_code == 422
    assert expired.json()["error"]["code"] == "CONFIRMATION_EXPIRED"

    # Re-preview then close restaurant via clock -> RESTAURANT_CLOSED on place
    cfm3 = client.post("/api/orders/preview", headers=auth_header(token_a), json={}).json()["confirmation_id"]
    mutable_clock[0] = FixedClock(datetime(2026, 12, 23, 3, 30, tzinfo=IST))
    closed = client.post("/api/orders", headers=auth_header(token_a), json={"confirmation_id": cfm3})
    assert closed.status_code == 422
    assert closed.json()["error"]["code"] == "RESTAURANT_CLOSED"


def test_high_value_requires_extra_confirmation_and_lifecycle_cancel(
    client: TestClient, db_session: Session
) -> None:
    # D0003 is ₹343 -> qty 7 = ₹2,401 + ₹29 = ₹2,430 > ₹2,000
    token = _setup_cart(client, budget=5000, dish_id="D0003", qty=7)
    p = client.post("/api/orders/preview", headers=auth_header(token), json={}).json()
    assert p["high_value_required"] is True
    cfm = p["confirmation_id"]

    # Without extra confirmation -> rejected
    blocked = client.post("/api/orders", headers=auth_header(token), json={"confirmation_id": cfm})
    assert blocked.status_code == 422
    assert blocked.json()["error"]["code"] == "HIGH_VALUE_CONFIRMATION_REQUIRED"

    # With explicit high_value_confirmed -> succeeds
    ok = client.post(
        "/api/orders",
        headers=auth_header(token),
        json={"confirmation_id": cfm, "high_value_confirmed": True},
    )
    assert ok.status_code == 201
    oid = ok.json()["id"]

    # Advance PLACED -> ACCEPTED -> PREPARING
    svc = OrderService(db_session)
    svc.transition_status(oid, to_status="ACCEPTED")
    svc.transition_status(oid, to_status="PREPARING")

    # Cancel rejected once PREPARING
    cancel = client.post(f"/api/orders/{oid}/cancel", headers=auth_header(token), json={"reason": "Too late"})
    assert cancel.status_code == 409

    # Cross-user track rejected
    other = client.post("/api/eval/token", json={"diet": "nonveg", "allergens": [], "city": "Bengaluru"}).json()["token"]
    assert client.get(f"/api/orders/{oid}", headers=auth_header(other)).status_code == 403
