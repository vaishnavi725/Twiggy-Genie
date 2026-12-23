"""Authenticated user profile, addresses, and preferences routes."""

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models.user import User
from app.schemas.user import (
    AddressCreateRequest,
    AddressOut,
    PreferenceOut,
    PreferenceUpsertRequest,
    ProfileOut,
    ProfileUpdateRequest,
)
from app.services.user_service import UserService

router = APIRouter(prefix="/api/users", tags=["users"])


@router.get("/me", response_model=ProfileOut)
def get_me(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ProfileOut:
    return UserService(db).get_profile(current_user.id)


@router.patch("/me", response_model=ProfileOut)
def update_me(
    payload: ProfileUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ProfileOut:
    return UserService(db).update_profile(current_user.id, payload)


@router.get("/me/addresses", response_model=list[AddressOut])
def list_addresses(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[AddressOut]:
    return UserService(db).list_addresses(current_user.id)


@router.post("/me/addresses", response_model=AddressOut, status_code=status.HTTP_201_CREATED)
def add_address(
    payload: AddressCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> AddressOut:
    return UserService(db).add_address(current_user.id, payload)


@router.delete("/me/addresses/{address_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_address(
    address_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> None:
    UserService(db).delete_address(current_user.id, address_id)


@router.get("/me/preferences", response_model=list[PreferenceOut])
def list_preferences(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[PreferenceOut]:
    return UserService(db).list_preferences(current_user.id)


@router.put("/me/preferences", response_model=PreferenceOut)
def upsert_preference(
    payload: PreferenceUpsertRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> PreferenceOut:
    return UserService(db).upsert_preference(current_user.id, payload)
