"""In-process thread-safe per-user pub/sub hub for real-time order SSE updates."""

from __future__ import annotations

import queue
import threading
from typing import Any


class OrderEventHub:
    """Delivers order status updates strictly to subscribers registered for the owning user_id."""

    def __init__(self, max_queue_size: int = 64) -> None:
        self._lock = threading.Lock()
        self._subs: dict[str, list[queue.Queue[dict[str, Any]]]] = {}
        self._max_queue_size = max_queue_size

    def subscribe(self, user_id: str) -> queue.Queue[dict[str, Any]]:
        q: queue.Queue[dict[str, Any]] = queue.Queue(maxsize=self._max_queue_size)
        with self._lock:
            self._subs.setdefault(user_id, []).append(q)
        return q

    def unsubscribe(self, user_id: str, q: queue.Queue[dict[str, Any]]) -> None:
        with self._lock:
            listeners = self._subs.get(user_id)
            if not listeners:
                return
            try:
                listeners.remove(q)
            except ValueError:
                pass
            if not listeners:
                self._subs.pop(user_id, None)

    def publish(self, user_id: str, payload: dict[str, Any]) -> int:
        """Publish an order update ONLY to active subscribers for `user_id`. Never blocks callers."""
        with self._lock:
            listeners = list(self._subs.get(user_id, ()))
        delivered = 0
        for q in listeners:
            try:
                q.put_nowait(payload)
                delivered += 1
            except queue.Full:
                try:
                    q.get_nowait()
                    q.put_nowait(payload)
                    delivered += 1
                except (queue.Empty, queue.Full):
                    pass
        return delivered

    def subscriber_count(self, user_id: str | None = None) -> int:
        with self._lock:
            if user_id is not None:
                return len(self._subs.get(user_id, ()))
            return sum(len(v) for v in self._subs.values())


order_event_hub = OrderEventHub()
