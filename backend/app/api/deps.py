"""Shared FastAPI dependencies: auth, optional auth, clock, and rate limiting."""

import time
from collections import defaultdict, deque
from threading import Lock

import jwt
from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.clock import Clock, SystemClock
from app.core.config import get_settings
from app.core.exceptions import AuthenticationError, RateLimitError
from app.core.security import decode_access_token
from app.db.session import get_db
from app.models.user import User

bearer_scheme = HTTPBearer(auto_error=False)


class SlidingWindowRateLimiter:
    """Thread-safe in-memory sliding-window limiter (Redis upgrade path documented)."""

    def __init__(self) -> None:
        self._buckets: dict[str, deque[float]] = defaultdict(deque)
        self._lock = Lock()

    def check(self, key: str, max_per_minute: int) -> None:
        if max_per_minute <= 0:
            return
        now = time.monotonic()
        window_start = now - 60.0
        with self._lock:
            q = self._buckets[key]
            while q and q[0] < window_start:
                q.popleft()
            if len(q) >= max_per_minute:
                raise RateLimitError()
            q.append(now)

    def reset(self) -> None:
        with self._lock:
            self._buckets.clear()


rate_limiter = SlidingWindowRateLimiter()


def get_clock() -> Clock:
    """Injectable clock dependency (overridden in tests via dependency_overrides)."""
    return SystemClock()


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    """Require valid Bearer JWT and return the authenticated User ORM row."""
    if not credentials or credentials.scheme.lower() != "bearer":
        raise AuthenticationError("Missing Bearer token.")
    try:
        payload = decode_access_token(credentials.credentials)
    except jwt.ExpiredSignatureError as exc:
        raise AuthenticationError("Token has expired.") from exc
    except jwt.PyJWTError as exc:
        raise AuthenticationError("Invalid authentication token.") from exc

    user_id = payload.get("sub")
    if not user_id:
        raise AuthenticationError("Token missing subject claim.")
    user = db.get(User, str(user_id))
    if not user:
        raise AuthenticationError("Authenticated user no longer exists.")
    return user


def get_optional_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User | None:
    """Return authenticated user when valid Bearer header is provided, else None."""
    if not credentials:
        return None
    return get_current_user(credentials, db)


def enforce_eval_rate_limit(request: Request) -> None:
    settings = get_settings()
    client_ip = request.client.host if request.client else "unknown"
    rate_limiter.check(f"eval:{client_ip}", settings.eval_token_rate_limit_per_minute)
