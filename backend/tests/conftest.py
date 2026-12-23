"""Shared pytest fixtures for Twiggy Genie backend tests."""

import os
from collections.abc import Generator
from datetime import datetime
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

# Configure safe test env BEFORE importing app
os.environ["DATABASE_URL"] = "sqlite:///:memory:"
os.environ["ENABLE_ORDER_SIMULATOR"] = "false"
os.environ["JWT_SECRET_KEY"] = "test-secret-key-at-least-32-characters-long!"
os.environ["APP_ENV"] = "test"

from app.api.deps import get_clock, rate_limiter
from app.core.clock import IST, FixedClock
from app.core.config import get_settings
from app.db.base import Base
from app.db.seed import seed_database
from app.db.session import get_db
from app.main import create_app
import app.models  # noqa: F401

get_settings.cache_clear()

TEST_DATA_DIR = Path(__file__).resolve().parents[2] / "data"
DEFAULT_OPEN_TIME = datetime(2026, 12, 22, 19, 30, tzinfo=IST)  # 19:30 IST — both 10-23 & 18-02 open!


@pytest.fixture()
def db_session() -> Generator[Session, None, None]:
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
        future=True,
    )
    Base.metadata.create_all(bind=engine)
    TestingSessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)
    db = TestingSessionLocal()
    seed_database(db, data_dir=TEST_DATA_DIR)
    try:
        yield db
    finally:
        db.close()
        engine.dispose()


@pytest.fixture()
def mutable_clock() -> list[FixedClock]:
    """Box holding current test clock so tests can flip time mid-flow (e.g. restaurant closes)."""
    return [FixedClock(DEFAULT_OPEN_TIME)]


@pytest.fixture()
def client(db_session: Session, mutable_clock: list[FixedClock]) -> Generator[TestClient, None, None]:
    rate_limiter.reset()
    app = create_app()

    def _override_db() -> Generator[Session, None, None]:
        yield db_session

    def _override_clock():
        return mutable_clock[0]

    app.dependency_overrides[get_db] = _override_db
    app.dependency_overrides[get_clock] = _override_clock

    with TestClient(app) as tc:
        yield tc


def auth_header(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}
