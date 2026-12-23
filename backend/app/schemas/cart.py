"""Cart request and response schemas."""

from pydantic import BaseModel, Field


class CartAddRequest(BaseModel):
    dish_id: str = Field(min_length=1, max_length=16)
    quantity: int = Field(default=1, ge=1, le=50)
    replace_restaurant: bool = False


class CartUpdateRequest(BaseModel):
    quantity: int = Field(ge=0, le=50)


class CartItemOut(BaseModel):
    id: str
    dish_id: str
    name: str
    veg_type: str
    jain_friendly: bool
    spice_level: int
    allergens_known: bool
    allergens: list[str]
    unit_price: int
    quantity: int
    line_total: int
    prep_minutes: int
    diet_ok: bool
    allergen_ok: bool
    safety_reason: str


class SafeBasketCheck(BaseModel):
    name: str
    passed: bool
    detail: str


class CartSummaryOut(BaseModel):
    cart_id: str
    version: int
    restaurant_id: str | None
    restaurant_name: str | None
    is_orderable_now: bool
    open_status_reason: str
    items: list[CartItemOut]
    item_count: int
    subtotal: int
    delivery_fee: int
    total_amount: int
    distance_km: float | None
    eta_minutes: int | None
    eta_source: str
    all_checks_passed: bool
    high_value_required: bool
    safety_checks: list[SafeBasketCheck]
