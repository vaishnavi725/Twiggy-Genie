"""In-process executor for the exact 8 registered Twiggy Genie MCP tools.

Lets the Planner / Search Agent / Order Agent reuse the real MCP tool definitions
and error contracts directly (zero logic duplication), while preserving per-request
DB session, user identity, and injectable IST clock via ContextVars.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.core.clock import Clock, SystemClock
from app.mcp.context import mcp_clock_ctx, mcp_session_ctx, mcp_user_id_ctx
from app.mcp.server import build_mcp_server


class _NonClosingSessionProxy:
    """Wraps a caller-owned SQLAlchemy Session so `with get_mcp_session() as db:` won't close it."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def __enter__(self) -> Session:
        return self._session

    def __exit__(self, exc_type: Any, exc: Any, tb: Any) -> bool:
        return False

    def __getattr__(self, name: str) -> Any:
        return getattr(self._session, name)


_CACHED_TOOL_FNS: dict[str, Callable[..., dict[str, Any]]] | None = None


def _load_tool_fns() -> dict[str, Callable[..., dict[str, Any]]]:
    global _CACHED_TOOL_FNS
    if _CACHED_TOOL_FNS is None:
        server = build_mcp_server()
        _CACHED_TOOL_FNS = {
            tool.name: tool.fn for tool in server._tool_manager.list_tools()  # type: ignore[attr-defined]
        }
    return _CACHED_TOOL_FNS


class MCPToolExecutor:
    """Concurrency-safe dispatcher that executes Twiggy Genie's exact 8 MCP tools."""

    def __init__(self, db: Session, user_id: str, clock: Clock | None = None) -> None:
        self.db = db
        self.user_id = user_id
        self.clock = clock or SystemClock()
        self._tools = _load_tool_fns()

    @property
    def tool_names(self) -> list[str]:
        return sorted(self._tools.keys())

    def call(self, tool_name: str, **kwargs: Any) -> dict[str, Any]:
        fn = self._tools.get(tool_name)
        if fn is None:
            raise ValueError(f"Unknown MCP tool: {tool_name}")

        proxy = _NonClosingSessionProxy(self.db)
        tok_user = mcp_user_id_ctx.set(self.user_id)
        tok_sess = mcp_session_ctx.set(proxy)  # type: ignore[arg-type]
        tok_clock = mcp_clock_ctx.set(self.clock)
        try:
            out = fn(**kwargs)
            return out.model_dump(mode="json") if isinstance(out, BaseModel) else out
        finally:
            mcp_user_id_ctx.reset(tok_user)
            mcp_session_ctx.reset(tok_sess)
            mcp_clock_ctx.reset(tok_clock)
