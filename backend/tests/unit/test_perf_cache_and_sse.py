"""Unit tests for static catalog cache safety invariants and incremental SSE streaming."""

from datetime import datetime

from fastapi.testclient import TestClient
from sqlalchemy import event
from sqlalchemy.orm import Session

from app.core.cache import clear_catalog_cache, get_catalog_snapshot
from app.core.clock import IST, FixedClock
from app.core.security import decode_access_token
from app.schemas.auth import EvalTokenRequest
from app.services.auth_service import AuthService
from app.services.cart_service import CartService
from app.services.catalog_service import CatalogService
from tests.conftest import auth_header


def test_catalog_cache_reduces_queries_and_preserves_safety(db_session: Session):
    """Repeated Discover/menu calls hit the static catalog cache with 0 catalog queries
    while STILL blocking unsafe allergens (incl. blank=UNKNOWN) and closed restaurants live."""
    clear_catalog_cache()
    clock = FixedClock(datetime(2026, 12, 22, 19, 30, tzinfo=IST))
    auth = AuthService(db_session)
    tok_allergic = auth.create_eval_token(
        EvalTokenRequest(diet="veg", allergens=["peanut"], city="Bengaluru", budget=500)
    ).token
    tok_open = auth.create_eval_token(
        EvalTokenRequest(diet="nonveg", allergens=[], city="Bengaluru", budget=1000)
    ).token
    uid_allergic = decode_access_token(tok_allergic)["sub"]
    uid_open = decode_access_token(tok_open)["sub"]

    svc = CatalogService(db_session, clock=clock)
    # Warm cache
    res1 = svc.search_restaurants(user_id=uid_allergic, city="Bengaluru", open_only=True)
    assert res1.total > 0

    engine = db_session.get_bind().engine
    queries: list[str] = []

    def listener(_conn, _cursor, stmt, _params, _ctx, _exe):
        queries.append(stmt)

    event.listen(engine, "before_cursor_execute", listener)
    try:
        # Repeat search + menu read must NOT query restaurants/dishes/dish_allergens
        res2 = svc.search_restaurants(user_id=uid_allergic, city="Bengaluru", open_only=True)
        menu_allergic = svc.get_menu("R001", user_id=uid_allergic, include_excluded=True)
        menu_open = svc.get_menu("R001", user_id=uid_open, include_excluded=True)
    finally:
        event.remove(engine, "before_cursor_execute", listener)

    assert res2.total == res1.total
    catalog_queries = [
        q
        for q in queries
        if any(t in q.lower() for t in ("from restaurants", "from dishes", "from dish_allergens"))
    ]
    assert catalog_queries == [], f"Expected 0 catalog queries on warm cache, got {len(catalog_queries)}"

    # Safety rules STILL enforced dynamically per user on cached data:
    # D0001 has blank allergens -> UNKNOWN -> blocked for allergic user, allowed for unrestricted user
    d1_allergic = next(d for d in menu_allergic.dishes if d.id == "D0001")
    d1_open = next(d for d in menu_open.dishes if d.id == "D0001")
    assert d1_allergic.allowed_for_user is False
    assert d1_allergic.unknown_allergens is True
    assert d1_open.allowed_for_user is True

    # Closed-hours IST clock STILL enforced dynamically on cached data (23:30 IST closes 10:00-23:00 R001)
    late_clock = FixedClock(datetime(2026, 12, 22, 23, 30, tzinfo=IST))
    late_menu = CatalogService(db_session, clock=late_clock).get_menu("R001", user_id=uid_open)
    assert late_menu.restaurant.is_orderable_now is False


def test_catalog_cache_never_caches_carts(db_session: Session):
    """Cart mutations are immediately visible and never served from catalog cache."""
    snap = get_catalog_snapshot(db_session)
    assert not hasattr(snap, "carts")
    assert not hasattr(snap, "orders")

    tok = AuthService(db_session).create_eval_token(
        EvalTokenRequest(diet="nonveg", allergens=[], city="Bengaluru", budget=1000)
    ).token
    uid = decode_access_token(tok)["sub"]
    cart_svc = CartService(db_session, clock=FixedClock(datetime(2026, 12, 22, 19, 30, tzinfo=IST)))
    c1 = cart_svc.get_summary(uid)
    assert c1.item_count == 0
    c2 = cart_svc.add_item(uid, dish_id="D0001", quantity=1)
    assert c2.item_count == 1
    c3 = cart_svc.get_summary(uid)
    assert c3.item_count == 1


def test_chat_sse_emits_thinking_before_done(client: TestClient):
    """POST /api/chat/stream must emit an immediate thinking event before done."""
    tok = client.post(
        "/api/eval/token",
        json={"diet": "veg", "allergens": ["peanut"], "city": "Bengaluru", "budget": 500},
    ).json()["token"]
    events: list[str] = []
    with client.stream(
        "POST",
        "/api/chat/stream",
        headers=auth_header(tok),
        json={"message": "spicy veg under 300"},
    ) as resp:
        assert resp.status_code == 200
        for line in resp.iter_lines():
            if line.startswith("event:"):
                events.append(line.split(":", 1)[1].strip())
    assert events[0] == "thinking"
    assert events[-1] == "done"
    assert "constraints_extracted" in events
