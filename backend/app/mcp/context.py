"""Per-request Bearer auth context and dependency injection hooks for MCP tools."""

import contextvars
from collections.abc import Callable

from sqlalchemy.orm import Session

from app.core.clock import Clock, SystemClock
from app.db.session import SessionLocal

# Set by BearerAuthMiddleware strictly from a verified JWT — never from tool arguments!
mcp_user_id_ctx: contextvars.ContextVar[str | None] = contextvars.ContextVar(
    "mcp_user_id", default=None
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
    return _session_factory()


def get_mcp_clock() -> Clock:
    return _clock_factory()
