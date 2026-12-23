"""Restaurant discovery and detail routes."""

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import get_clock, get_optional_user
from app.core.clock import Clock
from app.db.session import get_db
from app.models.user import User
from app.schemas.catalog import RestaurantListResponse, RestaurantSummaryOut
from app.services.catalog_service import CatalogService

router = APIRouter(prefix="/api/restaurants", tags=["restaurants"])


@router.get("", response_model=RestaurantListResponse)
def search_restaurants(
    city: str | None = None,
    cuisine: str | None = None,
    search: str | None = None,
    diet: str | None = None,
    allergens: list[str] | None = Query(default=None),
    max_price_band: int | None = Query(default=None, ge=1, le=4),
    min_rating: float | None = Query(default=None, ge=0, le=5),
    open_only: bool = False,
    max_eta_minutes: int | None = Query(default=None, ge=1),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    current_user: User | None = Depends(get_optional_user),
    clock: Clock = Depends(get_clock),
    db: Session = Depends(get_db),
) -> RestaurantListResponse:
    return CatalogService(db, clock=clock).search_restaurants(
        user_id=current_user.id if current_user else None,
        city=city,
        cuisine=cuisine,
        search=search,
        diet=diet,
        allergens=allergens,
        max_price_band=max_price_band,
        min_rating=min_rating,
        open_only=open_only,
        max_eta_minutes=max_eta_minutes,
        page=page,
        page_size=page_size,
    )


@router.get("/{restaurant_id}", response_model=RestaurantSummaryOut)
def get_restaurant(
    restaurant_id: str,
    current_user: User | None = Depends(get_optional_user),
    clock: Clock = Depends(get_clock),
    db: Session = Depends(get_db),
) -> RestaurantSummaryOut:
    return CatalogService(db, clock=clock).get_restaurant_detail(
        restaurant_id, user_id=current_user.id if current_user else None
    )
