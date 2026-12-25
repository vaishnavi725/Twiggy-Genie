"""Two-phase order routes: preview, place, list, live SSE stream, track, and cancel."""

import asyncio
import json
import queue
from collections.abc import AsyncGenerator

from fastapi import APIRouter, Depends, Header, Request, status
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.api.deps import get_clock, get_current_user
from app.core.clock import Clock
from app.core.order_events import order_event_hub
from app.db.session import get_db
from app.models.user import User
from app.schemas.order import (
    OrderCancelRequest,
    OrderOut,
    OrderPlaceRequest,
    OrderPreviewRequest,
    OrderPreviewResponse,
)
from app.services.order_service import OrderService

router = APIRouter(prefix="/api/orders", tags=["orders"])

ACTIVE_ORDER_STATUSES = frozenset({"PLACED", "ACCEPTED", "PREPARING", "OUT_FOR_DELIVERY"})
SSE_HEARTBEAT_SECONDS = 15.0
SSE_POLL_INTERVAL_SECONDS = 0.2


@router.post("/preview", response_model=OrderPreviewResponse)
def preview_order(
    payload: OrderPreviewRequest,
    current_user: User = Depends(get_current_user),
    clock: Clock = Depends(get_clock),
    db: Session = Depends(get_db),
) -> OrderPreviewResponse:
    return OrderService(db, clock=clock).preview_order(
        current_user.id,
        address_id=payload.address_id,
        request_max_budget=payload.request_max_budget,
    )


@router.post("", response_model=OrderOut, status_code=status.HTTP_201_CREATED)
def place_order(
    payload: OrderPlaceRequest,
    idempotency_key_header: str | None = Header(default=None, alias="Idempotency-Key"),
    current_user: User = Depends(get_current_user),
    clock: Clock = Depends(get_clock),
    db: Session = Depends(get_db),
) -> OrderOut:
    return OrderService(db, clock=clock).place_order(
        current_user.id,
        confirmation_id=payload.confirmation_id,
        high_value_confirmed=payload.high_value_confirmed,
        idempotency_key=payload.idempotency_key or idempotency_key_header,
    )


@router.get("", response_model=list[OrderOut])
def list_orders(
    current_user: User = Depends(get_current_user),
    clock: Clock = Depends(get_clock),
    db: Session = Depends(get_db),
) -> list[OrderOut]:
    return OrderService(db, clock=clock).list_orders(current_user.id)


@router.get("/stream")
async def stream_orders(
    request: Request,
    once: bool = False,
    current_user: User = Depends(get_current_user),
    clock: Clock = Depends(get_clock),
    db: Session = Depends(get_db),
) -> StreamingResponse:
    """Authenticated SSE stream pushing live status updates strictly for the current user's orders."""
    user_id = current_user.id
    # Subscribe BEFORE reading snapshot so no transition between snapshot and loop is missed.
    sub_queue = order_event_hub.subscribe(user_id)
    try:
        initial_active = [
            o.model_dump(mode="json")
            for o in OrderService(db, clock=clock).list_orders(user_id)
            if o.status in ACTIVE_ORDER_STATUSES
        ]
    except Exception:
        order_event_hub.unsubscribe(user_id, sub_queue)
        raise
    # Release DB read transaction before holding the SSE stream open.
    db.rollback()

    async def event_gen() -> AsyncGenerator[str, None]:
        try:
            yield f"event: order_snapshot\ndata: {json.dumps({'orders': initial_active})}\n\n"
            if once:
                return
            loop = asyncio.get_running_loop()
            last_ping = loop.time()
            while True:
                if await request.is_disconnected():
                    break
                emitted = False
                while True:
                    try:
                        payload = sub_queue.get_nowait()
                    except queue.Empty:
                        break
                    # Defense in depth: never emit another user's order even if misrouted.
                    if payload.get("user_id") != user_id:
                        continue
                    yield f"event: order_update\ndata: {json.dumps(payload)}\n\n"
                    emitted = True
                    last_ping = loop.time()
                if not emitted and (loop.time() - last_ping) >= SSE_HEARTBEAT_SECONDS:
                    yield ": ping\n\n"
                    last_ping = loop.time()
                await asyncio.sleep(SSE_POLL_INTERVAL_SECONDS)
        finally:
            order_event_hub.unsubscribe(user_id, sub_queue)

    return StreamingResponse(
        event_gen(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@router.get("/{order_id}", response_model=OrderOut)
def track_order(
    order_id: str,
    current_user: User = Depends(get_current_user),
    clock: Clock = Depends(get_clock),
    db: Session = Depends(get_db),
) -> OrderOut:
    return OrderService(db, clock=clock).track_order(current_user.id, order_id)


@router.post("/{order_id}/cancel", response_model=OrderOut)
def cancel_order(
    order_id: str,
    payload: OrderCancelRequest = OrderCancelRequest(),
    current_user: User = Depends(get_current_user),
    clock: Clock = Depends(get_clock),
    db: Session = Depends(get_db),
) -> OrderOut:
    return OrderService(db, clock=clock).cancel_order(
        current_user.id, order_id, reason=payload.reason
    )
