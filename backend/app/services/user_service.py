"""User profile, address, and preference management service."""

from sqlalchemy.orm import Session

from app.core.exceptions import GuardrailViolationError, NotFoundError
from app.core.normalization import (
    DEFAULT_CITY_COORDS,
    normalize_allergens,
    normalize_city,
    normalize_diet,
)
from app.repositories.user_repo import UserRepository
from app.schemas.user import (
    AddressCreateRequest,
    AddressOut,
    PreferenceOut,
    PreferenceUpsertRequest,
    ProfileOut,
    ProfileUpdateRequest,
)


class UserService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.users = UserRepository(db)

    def get_profile(self, user_id: str) -> ProfileOut:
        user = self.users.get_by_id(user_id)
        if not user:
            raise NotFoundError("User", user_id)
        profile = self.users.get_profile(user_id)
        if not profile:
            raise NotFoundError("Profile", user_id)
        return ProfileOut(
            user_id=user.id,
            email=user.email,
            full_name=user.full_name,
            diet=profile.diet,
            allergens=list(profile.allergens or []),
            default_budget=profile.default_budget,
            city=profile.city,
            is_eval=user.is_eval,
        )

    def update_profile(self, user_id: str, payload: ProfileUpdateRequest) -> ProfileOut:
        user = self.users.get_by_id(user_id)
        profile = self.users.get_profile(user_id)
        if not user or not profile:
            raise NotFoundError("User", user_id)

        if payload.full_name is not None:
            user.full_name = payload.full_name.strip()
        if payload.diet is not None:
            try:
                profile.diet = normalize_diet(payload.diet)
            except ValueError as exc:
                raise GuardrailViolationError("INVALID_DIET", str(exc)) from exc
        if payload.allergens is not None:
            profile.allergens = normalize_allergens(payload.allergens)
        if payload.default_budget is not None:
            profile.default_budget = payload.default_budget
        if payload.city is not None:
            profile.city = normalize_city(payload.city) or profile.city

        self.db.commit()
        return self.get_profile(user_id)

    def list_addresses(self, user_id: str) -> list[AddressOut]:
        return [
            AddressOut(
                id=a.id,
                label=a.label,
                line1=a.line1,
                city=a.city,
                lat=a.lat,
                lng=a.lng,
                is_default=a.is_default,
            )
            for a in self.users.list_addresses(user_id)
        ]

    def add_address(self, user_id: str, payload: AddressCreateRequest) -> AddressOut:
        city = normalize_city(payload.city) or payload.city.strip()
        default_lat, default_lng = DEFAULT_CITY_COORDS.get(city, DEFAULT_CITY_COORDS["Bengaluru"])
        lat = payload.lat if payload.lat is not None else default_lat
        lng = payload.lng if payload.lng is not None else default_lng
        addr = self.users.add_address(
            user_id=user_id,
            label=payload.label.strip(),
            line1=payload.line1.strip(),
            city=city,
            lat=lat,
            lng=lng,
            is_default=payload.is_default,
        )
        self.db.commit()
        return AddressOut(
            id=addr.id,
            label=addr.label,
            line1=addr.line1,
            city=addr.city,
            lat=addr.lat,
            lng=addr.lng,
            is_default=addr.is_default,
        )

    def delete_address(self, user_id: str, address_id: str) -> None:
        if not self.users.delete_address(user_id, address_id):
            raise NotFoundError("Address", address_id)
        self.db.commit()

    def list_preferences(self, user_id: str) -> list[PreferenceOut]:
        return [
            PreferenceOut(key=p.key, value=p.value)
            for p in self.users.list_preferences(user_id)
        ]

    def upsert_preference(self, user_id: str, payload: PreferenceUpsertRequest) -> PreferenceOut:
        pref = self.users.upsert_preference(user_id, payload.key.strip(), payload.value)
        self.db.commit()
        return PreferenceOut(key=pref.key, value=pref.value)
