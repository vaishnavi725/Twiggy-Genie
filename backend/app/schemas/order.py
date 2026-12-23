"""Order preview, placement, tracking, and cancellation schemas."""

from datetime import datetime

from pydantic import BaseModel, Field

from app.schemas.cart import SafeBasketCheck


class OrderPreviewRequest(BaseModel):
    address_id: str | None = None
    request_max_budget: int | None = Field(default=None, gt=0)


class OrderPreviewResponse(BaseModel):
    confirmation_id: str
    expires_at: datetime
    cart_version: int
    restaurant_id: str
    restaurant_name: str
    items: list[dict]
    subtotal: int
    delivery_fee: int
    total_amount: int
    eta_minutes: int
    distance_km: float
    eta_source: str
    delivery_address_text: str
    high_value_required: bool
    high_value_message: str | None = None
    all_checks_passed: bool
    safety_checks: list[SafeBasketCheck]


class OrderPlaceRequest(BaseModel):
    confirmation_id: str = Field(min_length=8, max_length=160)
    high_value_confirmed: bool = False
    idempotency_key: str | None = Field(default=None, max_length=120)


class OrderItemOut(BaseModel):
    dish_id: str
    name: str
    unit_price: int
    quantity: int
    line_total: int


class OrderStatusHistoryOut(BaseModel):
    from_status: str | None
    to_status: str
    actor: str
    note: str
    created_at: datetime


class OrderOut(BaseModel):
    id: str
    user_id: str
    restaurant_id: str
    restaurant_name: str
    status: str
    subtotal: int
    delivery_fee: int
    total_amount: int
    eta_minutes: int
    delivery_address_text: str
    delivery_lat: float
    delivery_lng: float
    items: list[OrderItemOut]
    status_history: list[OrderStatusHistoryOut]
    created_at: datetime
    updated_at: datetime


class OrderCancelRequest(BaseModel):
    reason: str = Field(default="Cancelled by user", max_length=255)
