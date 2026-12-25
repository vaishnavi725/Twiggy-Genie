"""Tests for authenticated, per-user order status SSE stream and event hub."""

import json
import queue

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.order_events import OrderEventHub, order_event_hub
from app.core.security import decode_access_token
from app.services.order_service import OrderService
from tests.conftest import auth_header


def _parse_sse(raw: str) -> list[tuple[str, dict]]:
    events: list[tuple[str, dict]] = []
    for block in raw.split("\n\n"):
        if not block.strip() or block.startswith(":"):
            continue
        ev_type = "message"
        data_lines: list[str] = []
        for line in block.splitlines():
            if line.startswith("event:"):
                ev_type = line[6:].strip()
            elif line.startswith("data:"):
                data_lines.append(line[5:].strip())
        if data_lines:
            events.append((ev_type, json.loads("".join(data_lines))))
    return events


def _issue_user(client: TestClient, *, diet: str = "veg", city: str = "Bengaluru", budget: int = 500) -> tuple[str, str]:
    tok = client.post(
        "/api/eval/token",
        json={"diet": diet, "allergens": ["peanut"], "city": city, "budget": budget},
    ).json()["token"]
    uid = str(decode_access_token(tok)["sub"])
    return tok, uid


def _place_d0003_order(client: TestClient, tok: str) -> dict:
    hdr = auth_header(tok)
    assert client.post("/api/cart/items", headers=hdr, json={"dish_id": "D0003", "quantity": 1}).status_code == 200
    prev = client.post("/api/orders/preview", headers=hdr, json={}).json()
    placed = client.post("/api/orders", headers=hdr, json={"confirmation_id": prev["confirmation_id"]})
    assert placed.status_code == 201
    return placed.json()


def test_order_stream_requires_valid_auth(client: TestClient) -> None:
    assert client.get("/api/orders/stream").status_code == 401
    assert client.get("/api/orders/stream", headers={"Authorization": "Bearer invalid.jwt.token"}).status_code == 401


def test_order_event_hub_isolates_users_strictly() -> None:
    hub = OrderEventHub(max_queue_size=2)
    qa = hub.subscribe("user-a")
    qb = hub.subscribe("user-b")
    try:
        assert hub.publish("user-a", {"id": "ord-a", "user_id": "user-a", "status": "PLACED"}) == 1
        assert qa.get_nowait()["id"] == "ord-a"
        try:
            qb.get_nowait()
            raise AssertionError("user-b must never receive user-a's event")
        except queue.Empty:
            pass
    finally:
        hub.unsubscribe("user-a", qa)
        hub.unsubscribe("user-b", qb)
        assert hub.subscriber_count() == 0


def test_order_lifecycle_publishes_only_to_owner(client: TestClient, db_session: Session) -> None:
    tok_a, uid_a = _issue_user(client)
    _, uid_b = _issue_user(client)

    qa = order_event_hub.subscribe(uid_a)
    qb = order_event_hub.subscribe(uid_b)
    try:
        order = _place_d0003_order(client, tok_a)
        ev_placed = qa.get_nowait()
        assert ev_placed["id"] == order["id"]
        assert ev_placed["status"] == "PLACED"
        assert ev_placed["user_id"] == uid_a

        OrderService(db_session).transition_status(order["id"], to_status="ACCEPTED", actor="test")
        ev_acc = qa.get_nowait()
        assert ev_acc["id"] == order["id"]
        assert ev_acc["status"] == "ACCEPTED"

        r_cancel = client.post(f"/api/orders/{order['id']}/cancel", headers=auth_header(tok_a), json={})
        assert r_cancel.status_code == 200
        ev_cancel = qa.get_nowait()
        assert ev_cancel["id"] == order["id"]
        assert ev_cancel["status"] == "CANCELLED"

        assert qb.empty(), "User B must not receive any of User A's order events"
    finally:
        order_event_hub.unsubscribe(uid_a, qa)
        order_event_hub.unsubscribe(uid_b, qb)


def test_order_stream_snapshot_is_user_isolated_and_track_route_still_works(client: TestClient) -> None:
    tok_a, _ = _issue_user(client)
    tok_b, _ = _issue_user(client)

    order_a = _place_d0003_order(client, tok_a)
    order_b = _place_d0003_order(client, tok_b)

    resp_a = client.get("/api/orders/stream?once=true", headers=auth_header(tok_a))
    assert resp_a.status_code == 200
    assert "text/event-stream" in resp_a.headers["content-type"]
    assert resp_a.headers.get("cache-control") == "no-cache"
    assert resp_a.headers.get("x-accel-buffering") == "no"
    events_a = _parse_sse(resp_a.text)
    assert events_a[0][0] == "order_snapshot"
    ids_a = [o["id"] for o in events_a[0][1]["orders"]]
    assert ids_a == [order_a["id"]]
    assert order_b["id"] not in ids_a

    # Existing /api/orders/{order_id} route must remain unaffected (not shadowed by /stream)
    track_a = client.get(f"/api/orders/{order_a['id']}", headers=auth_header(tok_a))
    assert track_a.status_code == 200
    assert track_a.json()["id"] == order_a["id"]
    assert client.get(f"/api/orders/{order_b['id']}", headers=auth_header(tok_a)).status_code == 403
