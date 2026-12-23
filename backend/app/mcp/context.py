"""Per-request Bearer auth context and dependency injection hooks for MCP tools."""

import contextvars
from collections.abc import Callable

from sqlalchemy.orm import Session

from app.core.clock import Clock, SystemClock
from app.db.session import SessionLocal

# Set by BearerAuthMiddleware (or in-process MCPToolExecutor) — never from tool arguments!
mcp_user_id_ctx: contextvars.ContextVar[str | None] = contextvars.ContextVar(
    "mcp_user_id", default=None
)
# Optional per-execution overrides so concurrent in-process agent calls remain isolated.
mcp_session_ctx: contextvars.ContextVar[Session | None] = contextvars.ContextVar(
    "mcp_session", default=None
)
mcp_clock_ctx: contextvars.ContextVar[Clock | None] = contextvars.ContextVar(
    "mcp_clock", default=None
)

_session_factory: Callable[[], Session] = SessionLocal
_clock_factory: Callable[[], Clock] = SystemClock


def set_mcp_runtime(
    *,
    session_factory: Callable[[], Session] | None = None,
    clock_factory: Callable[[], Clock] | None = None,
) -> None:
    """Allow tests to inject isolated DB session factory and deterministic IST clock."""
    global _session_factory, _clock_factory
    if session_factory is not None:
        _session_factory = session_factory
    if clock_factory is not None:
        _clock_factory = clock_factory


def get_mcp_session() -> Session:
    override = mcp_session_ctx.get()
    if override is not None:
        return override
    return _session_factory()


def get_mcp_clock() -> Clock:
    override = mcp_clock_ctx.get()
    if override is not None:
        return override
    return _clock_factory()
