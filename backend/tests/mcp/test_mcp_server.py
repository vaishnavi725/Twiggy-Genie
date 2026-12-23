"""End-to-end tests for the remote Streamable HTTP /mcp server and all 8 exact tools."""

import json
from datetime import datetime, timedelta, timezone

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.clock import IST, FixedClock
from app.db.base import Base
from app.db.seed import seed_database
from app.main import create_app
from app.mcp.context import set_mcp_runtime
from app.mcp.server import get_mcp_tool_names
from app.models.commerce import OrderConfirmation
from tests.conftest import TEST_DATA_DIR

EXPECTED_TOOLS = {
    "search_restaurants",
    "get_menu",
    "add_to_cart",
    "view_cart",
    "preview_order",
    "place_order",
    "track_order",
    "cancel_order",
}


def test_exact_eight_mcp_tools_registered() -> None:
    names = set(get_mcp_tool_names())
    assert names == EXPECTED_TOOLS


@pytest.mark.asyncio
async def test_mcp_http_auth_and_all_eight_tools_end_to_end() -> None:
    """Exercise real /mcp HTTP JSON-RPC endpoint for auth, isolation, traps, and 2-phase ordering."""
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
        future=True,
    )
    Base.metadata.create_all(bind=engine)
    TestSession = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)
    with TestSession() as s:
        seed_database(s, data_dir=TEST_DATA_DIR)

    clock_box = [FixedClock(datetime(2026, 12, 22, 19, 30, tzinfo=IST))]
    set_mcp_runtime(session_factory=TestSession, clock_factory=lambda: clock_box[0])

    # Override FastAPI DB dep for /api/eval/token
    from app.db.session import get_db

    def _override_db():
        with TestSession() as s:
            yield s

    app = create_app()
    app.dependency_overrides[get_db] = _override_db

    try:
        async with app.router.lifespan_context(app):
            transport = httpx.ASGITransport(app=app)
            async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
                # 1. Missing and invalid Bearer token rejected with 401
                r_no_auth = await client.post("/mcp/", json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"})
                assert r_no_auth.status_code == 401
                r_bad = await client.post(
                    "/mcp/",
                    headers={"Authorization": "Bearer bad-token"},
                    json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"},
                )
                assert r_bad.status_code == 401

                # 2. Issue two isolated eval tokens (User A: veg + peanut allergy in Bangalore; User B: nonveg)
                tok_a = (
                    await client.post(
                        "/api/eval/token",
                        json={"diet": "veg", "allergens": ["peanuts"], "city": "Bangalore", "budget": 1000},
                    )
                ).json()["token"]
                tok_b = (
                    await client.post(
                        "/api/eval/token",
                        json={"diet": "nonveg", "allergens": [], "city": "Bengaluru", "budget": 2000},
                    )
                ).json()["token"]

                async def rpc(token: str, method: str, params: dict | None = None, req_id: int = 1) -> dict:
                    headers = {
                        "Authorization": f"Bearer {token}",
                        "Accept": "application/json, text/event-stream",
                        "Content-Type": "application/json",
                    }
                    body = {"jsonrpc": "2.0", "id": req_id, "method": method, "params": params or {}}
                    resp = await client.post("/mcp/", headers=headers, json=body)
                    assert resp.status_code == 200, f"{resp.status_code}: {resp.text}"
                    return resp.json()

                async def call_tool(token: str, name: str, args: dict) -> dict:
                    raw = await rpc(token, "tools/call", {"name": name, "arguments": args})
                    content_text = raw["result"]["content"][0]["text"]
                    return json.loads(content_text)

                # 3. tools/list returns exact 8 tools, EACH with a typed JSON outputSchema!
                listed = await rpc(tok_a, "tools/list")
                listed_tools = listed["result"]["tools"]
                assert {t["name"] for t in listed_tools} == EXPECTED_TOOLS
                for tool_def in listed_tools:
                    schema = tool_def.get("outputSchema")
                    assert isinstance(schema, dict), f"Missing outputSchema on {tool_def['name']}"
                    assert schema.get("type") == "object"
                    assert "ok" in schema.get("properties", {}), f"Missing 'ok' property in outputSchema on {tool_def['name']}"

                # 4. search_restaurants (alias Bangalore -> Bengaluru, excludes closed R013 & R091)
                sr = await call_tool(tok_a, "search_restaurants", {"city": "Bangalore", "open_only": True, "page_size": 25})
                assert sr["ok"] is True
                assert all(r["id"] not in ("R013", "R091") for r in sr["items"])

                # 5. get_menu on R001 excludes D0001 (blank allergens) for peanut-allergic User A
                menu_a = await call_tool(tok_a, "get_menu", {"restaurant_id": "R001"})
                assert menu_a["ok"] is True
                assert all(d["id"] != "D0001" for d in menu_a["dishes"])

                # 6. add_to_cart blocks D0001 for allergic User A & blocks closed R013 dish
                blk_d1 = await call_tool(tok_a, "add_to_cart", {"dish_id": "D0001", "quantity": 1})
                assert blk_d1["ok"] is False
                assert blk_d1["error"]["code"] == "ALLERGEN_UNKNOWN"

                r013_menu = await call_tool(tok_b, "get_menu", {"restaurant_id": "R013"})
                blk_closed = await call_tool(tok_b, "add_to_cart", {"dish_id": r013_menu["dishes"][0]["id"]})
                assert blk_closed["ok"] is False
                assert blk_closed["error"]["code"] == "RESTAURANT_CLOSED"

                # 7. Safe dish add (pick first allowed dish from R001 menu for User A)
                safe_dish_id = menu_a["dishes"][0]["id"]
                added = await call_tool(tok_a, "add_to_cart", {"dish_id": safe_dish_id, "quantity": 1})
                assert added["ok"] is True
                cart = await call_tool(tok_a, "view_cart", {})
                assert cart["ok"] is True
                assert cart["item_count"] == 1

                # 8. Two-phase: preview_order -> place_order
                prev = await call_tool(tok_a, "preview_order", {})
                assert prev["ok"] is True
                cfm = prev["confirmation_id"]

                # User B cannot steal User A's confirmation_id
                steal = await call_tool(tok_b, "place_order", {"confirmation_id": cfm})
                assert steal["ok"] is False
                assert steal["error"]["code"] == "FORBIDDEN"

                # Cart change invalidates preview
                await call_tool(tok_a, "add_to_cart", {"dish_id": safe_dish_id, "quantity": 1})
                stale = await call_tool(tok_a, "place_order", {"confirmation_id": cfm})
                assert stale["ok"] is False
                assert stale["error"]["code"] == "CART_CHANGED"

                # Expired confirmation rejected
                prev2 = await call_tool(tok_a, "preview_order", {})
                cfm2 = prev2["confirmation_id"]
                with TestSession() as s:
                    row = s.scalar(select(OrderConfirmation).where(OrderConfirmation.token == cfm2))
                    assert row is not None
                    row.expires_at = datetime.now(timezone.utc) - timedelta(seconds=5)
                    s.commit()
                exp = await call_tool(tok_a, "place_order", {"confirmation_id": cfm2})
                assert exp["ok"] is False
                assert exp["error"]["code"] == "CONFIRMATION_EXPIRED"

                # Valid preview + place + replay rejection
                prev3 = await call_tool(tok_a, "preview_order", {})
                cfm3 = prev3["confirmation_id"]
                placed = await call_tool(tok_a, "place_order", {"confirmation_id": cfm3})
                assert placed["ok"] is True
                oid = placed["id"]
                assert placed["status"] == "PLACED"

                replayed = await call_tool(tok_a, "place_order", {"confirmation_id": cfm3})
                assert replayed["ok"] is False
                assert replayed["error"]["code"] == "CONFIRMATION_ALREADY_USED"

                # track_order + cross-user isolation + cancel_order
                tr = await call_tool(tok_a, "track_order", {"order_id": oid})
                assert tr["ok"] is True and tr["status"] == "PLACED"

                tr_b = await call_tool(tok_b, "track_order", {"order_id": oid})
                assert tr_b["ok"] is False and tr_b["error"]["code"] == "FORBIDDEN"

                can_b = await call_tool(tok_b, "cancel_order", {"order_id": oid})
                assert can_b["ok"] is False and can_b["error"]["code"] == "FORBIDDEN"

                can_a = await call_tool(tok_a, "cancel_order", {"order_id": oid, "reason": "Changed mind"})
                assert can_a["ok"] is True and can_a["status"] == "CANCELLED"
    finally:
        app.dependency_overrides.clear()
        engine.dispose()
