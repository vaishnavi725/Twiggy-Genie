"""Authenticated cart routes."""

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import get_clock, get_current_user
from app.core.clock import Clock
from app.db.session import get_db
from app.models.user import User
from app.schemas.cart import CartAddRequest, CartSummaryOut, CartUpdateRequest
from app.services.cart_service import CartService

router = APIRouter(prefix="/api/cart", tags=["cart"])


@router.get("", response_model=CartSummaryOut)
def get_cart(
    address_id: str | None = None,
    request_max_budget: int | None = Query(default=None, gt=0),
    current_user: User = Depends(get_current_user),
    clock: Clock = Depends(get_clock),
    db: Session = Depends(get_db),
) -> CartSummaryOut:
    return CartService(db, clock=clock).get_summary(
        current_user.id, address_id=address_id, request_max_budget=request_max_budget
    )


@router.post("/items", response_model=CartSummaryOut)
def add_cart_item(
    payload: CartAddRequest,
    current_user: User = Depends(get_current_user),
    clock: Clock = Depends(get_clock),
    db: Session = Depends(get_db),
) -> CartSummaryOut:
    return CartService(db, clock=clock).add_item(
        current_user.id,
        dish_id=payload.dish_id,
        quantity=payload.quantity,
        replace_restaurant=payload.replace_restaurant,
    )


@router.patch("/items/{dish_id}", response_model=CartSummaryOut)
def update_cart_item(
    dish_id: str,
    payload: CartUpdateRequest,
    current_user: User = Depends(get_current_user),
    clock: Clock = Depends(get_clock),
    db: Session = Depends(get_db),
) -> CartSummaryOut:
    return CartService(db, clock=clock).update_item(
        current_user.id, dish_id=dish_id, quantity=payload.quantity
    )


@router.delete("/items/{dish_id}", response_model=CartSummaryOut)
def remove_cart_item(
    dish_id: str,
    current_user: User = Depends(get_current_user),
    clock: Clock = Depends(get_clock),
    db: Session = Depends(get_db),
) -> CartSummaryOut:
    return CartService(db, clock=clock).remove_item(current_user.id, dish_id=dish_id)


@router.delete("", response_model=CartSummaryOut)
def clear_cart(
    current_user: User = Depends(get_current_user),
    clock: Clock = Depends(get_clock),
    db: Session = Depends(get_db),
) -> CartSummaryOut:
    return CartService(db, clock=clock).clear_cart(current_user.id)
