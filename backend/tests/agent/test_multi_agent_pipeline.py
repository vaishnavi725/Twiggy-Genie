"""Tests for multi-agent Planner -> SearchAgent -> SafetyGate -> OrderAgent over MCP tools."""

import re
from datetime import datetime

from sqlalchemy.orm import Session

from app.agents.genie_agent import GenieAgent
from app.core.clock import IST, FixedClock
from app.core.security import decode_access_token
from app.guardrails.cart_gate import CartSafetyGate
from app.mcp.executor import MCPToolExecutor
from app.schemas.auth import EvalTokenRequest
from app.services.auth_service import AuthService

EXPECTED_TOOLS = sorted(
    [
        "search_restaurants",
        "get_menu",
        "add_to_cart",
        "view_cart",
        "preview_order",
        "place_order",
        "track_order",
        "cancel_order",
    ]
)


def test_mcp_executor_exposes_exact_eight_tools(db_session: Session) -> None:
    token = AuthService(db_session).create_eval_token(
        EvalTokenRequest(diet="veg", allergens=["peanut"], city="Bengaluru", budget=500)
    ).token
    uid = decode_access_token(token)["sub"]
    exec_ = MCPToolExecutor(db_session, user_id=uid, clock=FixedClock(datetime(2026, 12, 22, 19, 0, tzinfo=IST)))
    assert exec_.tool_names == EXPECTED_TOOLS
    res = exec_.call("search_restaurants", city="Bangalore", open_only=True, page_size=5)
    assert res["ok"] is True
    assert len(res["items"]) > 0


def test_cart_safety_gate_blocks_unsafe_mutations(db_session: Session) -> None:
    clock = FixedClock(datetime(2026, 12, 22, 19, 0, tzinfo=IST))
    token = AuthService(db_session).create_eval_token(
        EvalTokenRequest(diet="veg", allergens=["peanut"], city="Bengaluru", budget=500)
    ).token
    uid = decode_access_token(token)["sub"]
    gate = CartSafetyGate(db_session, clock=clock)

    # Blank allergen D0001 blocked for allergic user
    r_unk = gate.check_dish_change(user_id=uid, dish_id="D0001", quantity=1)
    assert r_unk.allowed is False
    assert any("UNKNOWN" in reason or "blank" in reason.lower() for reason in r_unk.blocking_reasons)

    # Closed restaurant R013 blocked (D0301 is in R013)
    r_closed = gate.check_dish_change(user_id=uid, dish_id="D0301", quantity=1)
    assert r_closed.allowed is False

    # Out-of-bounds quantity blocked
    r_qty = gate.check_dish_change(user_id=uid, dish_id="D0003", quantity=0)
    assert r_qty.allowed is False


def test_planner_search_gate_order_pipeline_and_no_raw_dish_ids(db_session: Session) -> None:
    clock = FixedClock(datetime(2026, 12, 22, 19, 0, tzinfo=IST))
    token = AuthService(db_session).create_eval_token(
        EvalTokenRequest(diet="veg", allergens=["peanut"], city="Bengaluru", budget=500)
    ).token
    uid = decode_access_token(token)["sub"]

    agent = GenieAgent(db_session, clock=clock)
    turn = agent.run_turn(
        user_id=uid,
        message="order something spicy under 300 that arrives in 30 minutes, no peanuts, I am vegetarian",
        use_llm_polish=False,
    )

    agents_ran = [s["agent"] for s in turn.agent_steps]
    assert agents_ran == ["Planner", "RAG Retriever", "Search Agent", "Safety Gate", "Order Agent"]

    tools_ran = [t["tool"] for t in turn.tool_trace]
    assert "search_restaurants" in tools_ran
    assert "add_to_cart" in tools_ran
    assert "preview_order" in tools_ran
    assert "place_order" not in tools_ran
    assert turn.order is None
    assert turn.preview is not None

    # No internal dish IDs leaked in user-facing assistant reply
    assert re.search(r"\bD\d{4}\b", turn.reply) is None
