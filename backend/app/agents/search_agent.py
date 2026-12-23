"""SearchAgent: combines MCP search_restaurants/get_menu with HybridMenuRAG and hard backend filters."""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Any

from sqlalchemy.orm import Session

from app.agents.constraint_engine import MergedConstraints
from app.agents.recommendation_engine import RecommendationEngine, RecommendationResult
from app.core.clock import Clock
from app.mcp.executor import MCPToolExecutor


@dataclass
class SearchAgentOutput:
    rec_result: RecommendationResult
    mcp_restaurant_count: int
    tool_calls: list[dict[str, Any]] = field(default_factory=list)
    agent_steps: list[dict[str, Any]] = field(default_factory=list)


class SearchAgent:
    """Specialized discovery sub-agent delegating catalog reads to MCP tools and HybridMenuRAG."""

    def __init__(self, db: Session, clock: Clock, mcp_exec: MCPToolExecutor) -> None:
        self.db = db
        self.clock = clock
        self.mcp = mcp_exec
        self.rec_engine = RecommendationEngine(db, clock=clock)

    def run(
        self,
        *,
        user_id: str,
        constraints: MergedConstraints,
        user_message: str,
    ) -> SearchAgentOutput:
        tool_calls: list[dict[str, Any]] = []
        steps: list[dict[str, Any]] = []

        # 1. Execute real MCP `search_restaurants` tool
        t0 = time.perf_counter()
        search_args = {
            "city": constraints.city,
            "cuisine": constraints.cuisine,
            "search": constraints.restaurant_query,
            "diet": constraints.diet,
            "allergens": constraints.allergens,
            "open_only": True,
            "max_eta_minutes": constraints.max_delivery_minutes,
            "page": 1,
            "page_size": 20,
        }
        mcp_res = self.mcp.call("search_restaurants", **search_args)
        mcp_items = mcp_res.get("items", []) if mcp_res.get("ok") else []
        t_mcp_ms = int((time.perf_counter() - t0) * 1000)
        tool_calls.append(
            {
                "tool": "search_restaurants",
                "agent": "Search Agent",
                "args": {k: v for k, v in search_args.items() if v is not None},
                "ok": bool(mcp_res.get("ok")),
                "summary": (
                    f"MCP returned {len(mcp_items)} open restaurant(s) in {constraints.city}"
                    if mcp_res.get("ok")
                    else str((mcp_res.get("error") or {}).get("message", "Search error"))
                ),
            }
        )

        # If a specific restaurant matched, also invoke MCP `get_menu` explicitly for traceability
        if constraints.restaurant_query and len(mcp_items) == 1:
            rid = mcp_items[0]["id"]
            menu_res = self.mcp.call(
                "get_menu",
                restaurant_id=rid,
                diet=constraints.diet,
                allergens=constraints.allergens,
                include_excluded=True,
            )
            tool_calls.append(
                {
                    "tool": "get_menu",
                    "agent": "Search Agent",
                    "args": {"restaurant_id": rid, "diet": constraints.diet, "allergens": constraints.allergens},
                    "ok": bool(menu_res.get("ok")),
                    "summary": (
                        f"MCP audited menu: {len(menu_res.get('dishes', []))} dishes, "
                        f"{menu_res.get('excluded_count', 0)} excluded by safety rules"
                        if menu_res.get("ok")
                        else str((menu_res.get("error") or {}).get("message", "Menu error"))
                    ),
                }
            )

        # 2. Hybrid semantic RAG retrieval + hard backend guardrail filtering
        t1 = time.perf_counter()
        rec_result = self.rec_engine.recommend(
            user_id=user_id,
            constraints=constraints,
            query_text=user_message,
            limit=5,
        )
        t_rag_ms = int((time.perf_counter() - t1) * 1000)

        top_terms = ", ".join(rec_result.rag_top_terms or []) or "exact/profile constraints"
        steps.append(
            {
                "agent": "RAG Retriever",
                "status": "done",
                "duration_ms": t_rag_ms,
                "summary": (
                    f"Scored {rec_result.rag_hits_count} menu item(s) by meaning ({top_terms}); "
                    "hard filters always enforced after retrieval."
                ),
            }
        )
        steps.append(
            {
                "agent": "Search Agent",
                "status": "done",
                "duration_ms": t_mcp_ms + t_rag_ms,
                "summary": (
                    f"Found {len(rec_result.recommendations)} verified match(es); "
                    f"excluded {rec_result.closed_restaurant_count} closed restaurant(s), "
                    f"{rec_result.excluded_diet_count} diet, "
                    f"{rec_result.excluded_allergen_count} allergen ({rec_result.excluded_unknown_allergen_count} UNKNOWN), "
                    f"{rec_result.excluded_budget_count} budget, {rec_result.excluded_eta_count} ETA."
                ),
            }
        )

        return SearchAgentOutput(
            rec_result=rec_result,
            mcp_restaurant_count=len(mcp_items),
            tool_calls=tool_calls,
            agent_steps=steps,
        )
