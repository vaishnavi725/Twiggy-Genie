"""Shared-link group order REST routes (all authenticated; no anonymous writes)."""

from fastapi import APIRouter, Depends, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.deps import get_clock, get_current_user
from app.core.clock import Clock
from app.db.session import get_db
from app.models.user import User
from app.services.group_order_service import GroupOrderService

router = APIRouter(prefix="/api/group-orders", tags=["group-orders"])


class CreateGroupOrderRequest(BaseModel):
    restaurant_id: str = Field(min_length=2, max_length=16)
    title: str = Field(default="Group Order", max_length=120)


class AddGroupItemRequest(BaseModel):
    dish_id: str = Field(min_length=2, max_length=16)
    quantity: int = Field(default=1, ge=1, le=50)


@router.post("", status_code=status.HTTP_201_CREATED)
def create_group_order(
    payload: CreateGroupOrderRequest,
    current_user: User = Depends(get_current_user),
    clock: Clock = Depends(get_clock),
    db: Session = Depends(get_db),
) -> dict:
    return GroupOrderService(db, clock=clock).create_group(
        current_user.id,
        restaurant_id=payload.restaurant_id,
        title=payload.title,
    )


@router.get("")
def list_group_orders(
    current_user: User = Depends(get_current_user),
    clock: Clock = Depends(get_clock),
    db: Session = Depends(get_db),
) -> list[dict]:
    return GroupOrderService(db, clock=clock).list_my_groups(current_user.id)


@router.get("/{share_code}")
def get_group_order(
    share_code: str,
    current_user: User = Depends(get_current_user),
    clock: Clock = Depends(get_clock),
    db: Session = Depends(get_db),
) -> dict:
    return GroupOrderService(db, clock=clock).get_group(share_code, viewer_user_id=current_user.id)


@router.post("/{share_code}/items")
def add_group_order_item(
    share_code: str,
    payload: AddGroupItemRequest,
    current_user: User = Depends(get_current_user),
    clock: Clock = Depends(get_clock),
    db: Session = Depends(get_db),
) -> dict:
    return GroupOrderService(db, clock=clock).add_item(
        share_code,
        user_id=current_user.id,
        dish_id=payload.dish_id,
        quantity=payload.quantity,
    )


@router.delete("/{share_code}/items/{item_id}")
def remove_group_order_item(
    share_code: str,
    item_id: str,
    current_user: User = Depends(get_current_user),
    clock: Clock = Depends(get_clock),
    db: Session = Depends(get_db),
) -> dict:
    return GroupOrderService(db, clock=clock).remove_item(
        share_code,
        user_id=current_user.id,
        item_id=item_id,
    )


@router.post("/{share_code}/import-to-cart")
def import_group_to_host_cart(
    share_code: str,
    current_user: User = Depends(get_current_user),
    clock: Clock = Depends(get_clock),
    db: Session = Depends(get_db),
) -> dict:
    return GroupOrderService(db, clock=clock).import_to_host_cart(
        share_code,
        host_user_id=current_user.id,
    )


@router.post("/{share_code}/cancel")
def cancel_group_order(
    share_code: str,
    current_user: User = Depends(get_current_user),
    clock: Clock = Depends(get_clock),
    db: Session = Depends(get_db),
) -> dict:
    return GroupOrderService(db, clock=clock).cancel_group(
        share_code,
        host_user_id=current_user.id,
    )
