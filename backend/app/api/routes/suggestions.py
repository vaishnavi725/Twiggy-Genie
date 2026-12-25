"""Time-of-day (IST) & weather-aware safe food suggestion endpoint."""

from typing import Literal

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import get_clock, get_current_user
from app.core.clock import Clock
from app.db.session import get_db
from app.models.user import User
from app.services.suggestions_service import SuggestionsService

router = APIRouter(prefix="/api/suggestions", tags=["suggestions"])


@router.get("")
def get_contextual_suggestions(
    city: str | None = Query(default=None),
    weather: Literal["auto", "rainy", "hot", "cold", "clear"] = Query(
        default="auto",
        description="auto | rainy | hot | cold | clear",
    ),
    limit: int = Query(default=6, ge=1, le=12),
    current_user: User = Depends(get_current_user),
    clock: Clock = Depends(get_clock),
    db: Session = Depends(get_db),
) -> dict:
    """Return diet/allergen/budget-safe suggestions ranked by IST time of day and weather."""
    return SuggestionsService(db, clock=clock).get_suggestions(
        current_user.id,
        city=city,
        weather=weather,
        limit=limit,
    )
