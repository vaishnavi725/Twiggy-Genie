"""Idempotent seeder for the 3 Twiggy Genie demo user accounts.

Profiles match real shapes from data/intents.json (#1, #8, #9).
Passwords are read from DEMO_USER_PASSWORD (local demo default if unset).
Uses RFC 2606 @example.com domain so Pydantic EmailStr / email-validator accepts them cleanly.
"""

import logging
import os

from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.db.session import SessionLocal
from app.repositories.user_repo import UserRepository

logger = logging.getLogger(__name__)

DEMO_USERS: list[dict] = [
    {
        "email": "aarav.veg@example.com",
        "full_name": "Aarav",
        "city": "Bengaluru",
        "diet": "veg",
        "allergens": ["peanut"],
        "default_budget": 500,
    },
    {
        "email": "kabir.nonveg@example.com",
        "full_name": "Kabir",
        "city": "Mumbai",
        "diet": "nonveg",
        "allergens": [],
        "default_budget": 1000,
    },
    {
        "email": "meera.jain@example.com",
        "full_name": "Meera",
        "city": "Delhi",
        "diet": "jain",
        "allergens": ["gluten"],
        "default_budget": 600,
    },
]


def get_demo_password() -> str:
    return os.environ.get("DEMO_USER_PASSWORD", "TwiggyDemo2026!")


def seed_demo_users(db: Session) -> dict[str, int]:
    """Ensure the 3 demo users exist with their exact safety profiles (idempotent)."""
    repo = UserRepository(db)
    pw_hash = hash_password(get_demo_password())
    created = 0
    existing = 0

    for spec in DEMO_USERS:
        user = repo.get_by_email(spec["email"])
        if user:
            existing += 1
            continue
        repo.create_user_with_profile(
            email=spec["email"],
            password_hash=pw_hash,
            full_name=spec["full_name"],
            diet=spec["diet"],
            allergens=spec["allergens"],
            default_budget=spec["default_budget"],
            city=spec["city"],
            is_eval=False,
        )
        created += 1

    db.commit()
    stats = {"created": created, "existing": existing, "total_demo_users": len(DEMO_USERS)}
    logger.info("Demo users seed completed", extra={"extra_data": stats})
    return stats


if __name__ == "__main__":
    with SessionLocal() as session:
        print(f"Demo user seed result: {seed_demo_users(session)}")
