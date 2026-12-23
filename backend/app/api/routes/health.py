"""Health and readiness check routes."""

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.session import get_db
from app.models.catalog import Dish, Restaurant

router = APIRouter(tags=["health"])


@router.get("/health")
def health_check(db: Session = Depends(get_db)) -> dict:
    """Liveness + DB + dataset count check."""
    settings = get_settings()
    rest_count = db.scalar(select(func.count(Restaurant.id))) or 0
    dish_count = db.scalar(select(func.count(Dish.id))) or 0
    return {
        "status": "ok",
        "service": settings.app_name,
        "env": settings.app_env,
        "restaurants": rest_count,
        "dishes": dish_count,
        "config": {
            "delivery_fee_inr": settings.delivery_fee_inr,
            "delivery_speed_kmh": settings.delivery_speed_kmh,
            "confirmation_ttl_seconds": settings.confirmation_ttl_seconds,
            "high_value_threshold_inr": settings.high_value_threshold_inr,
        },
    }
