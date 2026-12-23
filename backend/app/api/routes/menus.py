"""Menu and dish detail routes."""

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import get_clock, get_optional_user
from app.core.clock import Clock
from app.db.session import get_db
from app.models.user import User
from app.schemas.catalog import DishOut, MenuResponse
from app.services.catalog_service import CatalogService

router = APIRouter(prefix="/api", tags=["menus"])


@router.get("/restaurants/{restaurant_id}/menu", response_model=MenuResponse)
def get_menu(
    restaurant_id: str,
    diet: str | None = None,
    allergens: list[str] | None = Query(default=None),
    max_price: int | None = Query(default=None, ge=1),
    min_spice: int | None = Query(default=None, ge=0, le=5),
    max_spice: int | None = Query(default=None, ge=0, le=5),
    search: str | None = None,
    include_excluded: bool = False,
    current_user: User | None = Depends(get_optional_user),
    clock: Clock = Depends(get_clock),
    db: Session = Depends(get_db),
) -> MenuResponse:
    return CatalogService(db, clock=clock).get_menu(
        restaurant_id,
        user_id=current_user.id if current_user else None,
        diet=diet,
        allergens=allergens,
        max_price=max_price,
        min_spice=min_spice,
        max_spice=max_spice,
        search=search,
        include_excluded=include_excluded,
    )


@router.get("/dishes/{dish_id}", response_model=DishOut)
def get_dish(
    dish_id: str,
    current_user: User | None = Depends(get_optional_user),
    clock: Clock = Depends(get_clock),
    db: Session = Depends(get_db),
) -> DishOut:
    return CatalogService(db, clock=clock).get_dish_detail(
        dish_id, user_id=current_user.id if current_user else None
    )
