"""BP-08 regression tests: verify constant/reduced DB round trips (no N+1, no closed-hours dish fetch)."""

from datetime import datetime

from fastapi.testclient import TestClient
from sqlalchemy import event
from sqlalchemy.orm import Session

from app.core.clock import IST, FixedClock
from tests.conftest import DEFAULT_OPEN_TIME, auth_header


def _count_queries(db: Session, fn) -> tuple[int, object]:
    queries: list[str] = []

    def _listener(conn, cursor, statement, parameters, context, executemany):
        queries.append(statement)

    engine = db.get_bind()
    event.listen(engine, "before_cursor_execute", _listener)
    try:
        res = fn()
    finally:
        event.remove(engine, "before_cursor_execute", _listener)
    return len(queries), res


def test_open_only_search_skips_dishes_when_all_closed(
    client: TestClient, db_session: Session, mutable_clock: list[FixedClock]
) -> None:
    mutable_clock[0] = FixedClock(datetime(2026, 12, 24, 0, 30, tzinfo=IST))
    n, resp = _count_queries(
        db_session,
        lambda: client.get("/api/restaurants?city=Bengaluru&open_only=true&page_size=20"),
    )
    assert resp.status_code == 200
    assert resp.json()["total"] == 0
    # Only SELECT restaurants (no dishes or dish_allergens queries!)
    assert n <= 2


def test_cart_summary_and_orders_list_batch_queries(
    client: TestClient, db_session: Session, mutable_clock: list[FixedClock]
) -> None:
    mutable_clock[0] = FixedClock(DEFAULT_OPEN_TIME)
    tok = client.post(
        "/api/eval/token",
        json={"diet": "nonveg", "allergens": [], "city": "Bengaluru", "budget": 5000},
    ).json()["token"]
    hdr = auth_header(tok)
    menu = client.get("/api/restaurants/R001/menu", headers=hdr).json()["dishes"]
    dish_ids = [d["id"] for d in menu[:3]]
    for did in dish_ids:
        assert client.post("/api/cart/items", headers=hdr, json={"dish_id": did, "quantity": 1}).status_code == 200

    # Cart with 3 items must batch dish lookups (not 1 query per item)
    cart_q, cart_resp = _count_queries(db_session, lambda: client.get("/api/cart", headers=hdr))
    assert cart_resp.status_code == 200
    assert len(cart_resp.json()["items"]) == 3
    assert cart_q <= 8

    # Place 3 orders, then verify list_orders stays O(1) queries (<= 6, not 3*3+1=10+)
    for _ in range(3):
        assert client.post("/api/cart/items", headers=hdr, json={"dish_id": dish_ids[0], "quantity": 1}).status_code == 200
        prev = client.post("/api/orders/preview", headers=hdr, json={}).json()
        assert client.post("/api/orders", headers=hdr, json={"confirmation_id": prev["confirmation_id"]}).status_code == 201

    ord_q, ord_resp = _count_queries(db_session, lambda: client.get("/api/orders", headers=hdr))
    assert ord_resp.status_code == 200
    assert len(ord_resp.json()) == 3
    assert ord_q <= 6
