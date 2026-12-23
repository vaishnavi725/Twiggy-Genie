"""Authentication and evaluation token service."""

import secrets
import uuid

from sqlalchemy.orm import Session

from app.core.exceptions import AuthenticationError, ConflictError, GuardrailViolationError
from app.core.normalization import normalize_allergens, normalize_city, normalize_diet
from app.core.security import create_access_token, hash_password, verify_password
from app.repositories.user_repo import UserRepository
from app.schemas.auth import (
    EvalTokenRequest,
    EvalTokenResponse,
    LoginRequest,
    RegisterRequest,
    TokenResponse,
)
from app.services.audit_service import AuditService


class AuthService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.users = UserRepository(db)
        self.audit = AuditService(db)

    def register(self, payload: RegisterRequest) -> TokenResponse:
        if self.users.get_by_email(payload.email):
            raise ConflictError("EMAIL_EXISTS", "An account with this email already exists.")
        try:
            diet = normalize_diet(payload.diet)
        except ValueError as exc:
            raise GuardrailViolationError("INVALID_DIET", str(exc)) from exc

        city = normalize_city(payload.city) or "Bengaluru"
        allergens = normalize_allergens(payload.allergens)
        user = self.users.create_user_with_profile(
            email=payload.email,
            password_hash=hash_password(payload.password),
            full_name=payload.full_name,
            diet=diet,
            allergens=allergens,
            default_budget=payload.default_budget,
            city=city,
            is_eval=False,
        )
        self.audit.record(
            user_id=user.id,
            event_type="user_registered",
            resource_type="user",
            resource_id=user.id,
            decision={"city": city, "diet": diet, "allergens": allergens},
        )
        self.db.commit()
        token = create_access_token(subject=user.id, email=user.email, is_eval=False)
        return TokenResponse(access_token=token, user_id=user.id, email=user.email)

    def login(self, payload: LoginRequest) -> TokenResponse:
        user = self.users.get_by_email(payload.email)
        if not user or not verify_password(payload.password, user.password_hash):
            raise AuthenticationError("Invalid email or password.")
        self.audit.record(
            user_id=user.id,
            event_type="user_login",
            resource_type="user",
            resource_id=user.id,
        )
        self.db.commit()
        token = create_access_token(subject=user.id, email=user.email, is_eval=user.is_eval)
        return TokenResponse(access_token=token, user_id=user.id, email=user.email)

    def create_eval_token(self, payload: EvalTokenRequest) -> EvalTokenResponse:
        """Create an isolated evaluation user with normalized profile and return Bearer JWT."""
        try:
            diet = normalize_diet(payload.diet)
        except ValueError as exc:
            raise GuardrailViolationError("INVALID_DIET", str(exc)) from exc

        city = normalize_city(payload.city) or "Bengaluru"
        allergens = normalize_allergens(payload.allergens)
        budget = payload.budget if payload.budget is not None else 1000
        unique_email = f"eval-{uuid.uuid4().hex[:12]}@twiggy-eval.local"
        random_pw = secrets.token_urlsafe(24)

        user = self.users.create_user_with_profile(
            email=unique_email,
            password_hash=hash_password(random_pw),
            full_name="Eval User",
            diet=diet,
            allergens=allergens,
            default_budget=budget,
            city=city,
            is_eval=True,
        )
        self.audit.record(
            user_id=user.id,
            event_type="eval_token_issued",
            resource_type="user",
            resource_id=user.id,
            decision={"diet": diet, "allergens": allergens, "city": city, "budget": budget},
        )
        self.db.commit()
        token = create_access_token(subject=user.id, email=user.email, is_eval=True)
        return EvalTokenResponse(token=token)
