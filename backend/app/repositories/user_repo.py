"""User, profile, address, and preference persistence repository."""

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.models.user import Address, Preference, Profile, User


class UserRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def get_by_id(self, user_id: str) -> User | None:
        return self.db.get(User, user_id)

    def get_by_email(self, email: str) -> User | None:
        return self.db.scalar(select(User).where(User.email == email.lower().strip()))

    def create_user_with_profile(
        self,
        *,
        email: str,
        password_hash: str,
        full_name: str,
        diet: str,
        allergens: list[str],
        default_budget: int,
        city: str,
        is_eval: bool = False,
    ) -> User:
        user = User(
            email=email.lower().strip(),
            password_hash=password_hash,
            full_name=full_name.strip(),
            is_eval=is_eval,
        )
        self.db.add(user)
        self.db.flush()
        profile = Profile(
            user_id=user.id,
            diet=diet,
            allergens=allergens,
            default_budget=default_budget,
            city=city,
        )
        self.db.add(profile)
        self.db.flush()
        return user

    def get_profile(self, user_id: str) -> Profile | None:
        return self.db.get(Profile, user_id)

    def list_addresses(self, user_id: str) -> list[Address]:
        return list(
            self.db.scalars(
                select(Address)
                .where(Address.user_id == user_id)
                .order_by(Address.is_default.desc(), Address.created_at.desc())
            ).all()
        )

    def get_address(self, user_id: str, address_id: str) -> Address | None:
        return self.db.scalar(
            select(Address).where(Address.id == address_id, Address.user_id == user_id)
        )

    def get_default_address(self, user_id: str) -> Address | None:
        return self.db.scalar(
            select(Address)
            .where(Address.user_id == user_id, Address.is_default.is_(True))
            .order_by(Address.created_at.desc())
        )

    def add_address(
        self,
        *,
        user_id: str,
        label: str,
        line1: str,
        city: str,
        lat: float,
        lng: float,
        is_default: bool,
    ) -> Address:
        if is_default:
            self.db.execute(
                update(Address)
                .where(Address.user_id == user_id)
                .values(is_default=False)
            )
        addr = Address(
            user_id=user_id,
            label=label,
            line1=line1,
            city=city,
            lat=lat,
            lng=lng,
            is_default=is_default,
        )
        self.db.add(addr)
        self.db.flush()
        return addr

    def delete_address(self, user_id: str, address_id: str) -> bool:
        addr = self.get_address(user_id, address_id)
        if not addr:
            return False
        self.db.delete(addr)
        self.db.flush()
        return True

    def list_preferences(self, user_id: str) -> list[Preference]:
        return list(
            self.db.scalars(select(Preference).where(Preference.user_id == user_id)).all()
        )

    def upsert_preference(self, user_id: str, key: str, value: dict) -> Preference:
        pref = self.db.scalar(
            select(Preference).where(Preference.user_id == user_id, Preference.key == key)
        )
        if pref:
            pref.value = value
        else:
            pref = Preference(user_id=user_id, key=key, value=value)
            self.db.add(pref)
        self.db.flush()
        return pref
