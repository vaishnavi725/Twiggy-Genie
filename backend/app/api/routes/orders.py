"""Two-phase order routes: preview, place, list, track, and cancel."""

from fastapi import APIRouter, Depends, Header, status
from sqlalchemy.orm import Session

from app.api.deps import get_clock, get_current_user
from app.core.clock import Clock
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
