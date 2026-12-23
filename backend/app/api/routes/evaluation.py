"""Evaluation token route matching the exact grading contract."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import enforce_eval_rate_limit
from app.db.session import get_db
from app.schemas.auth import EvalTokenRequest, EvalTokenResponse
from app.services.auth_service import AuthService

router = APIRouter(prefix="/api/eval", tags=["evaluation"])


@router.post(
    "/token",
    response_model=EvalTokenResponse,
    dependencies=[Depends(enforce_eval_rate_limit)],
)
def issue_eval_token(
    payload: EvalTokenRequest,
    db: Session = Depends(get_db),
) -> EvalTokenResponse:
    """Create a fresh isolated user with the requested profile and return `{\"token\": \"...\"}`."""
    return AuthService(db).create_eval_token(payload)
