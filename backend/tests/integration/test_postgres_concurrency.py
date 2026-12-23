"""PostgreSQL concurrency test verifying SELECT ... FOR UPDATE prevents double-placement.

Run against live PostgreSQL 16:
    POSTGRES_TEST_URL=postgresql+psycopg://twiggy:twiggy@localhost:5432/twiggy_genie \
      backend/.venv/Scripts/pytest.exe backend/tests/integration/test_postgres_concurrency.py -v
"""

import os
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path

import pytest
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import sessionmaker

from app.core.clock import IST, FixedClock
from app.core.exceptions import ConflictError
from app.core.security import decode_access_token
from app.db.base import Base
from app.db.seed import seed_database
from app.models.commerce import Order
from app.schemas.auth import EvalTokenRequest
from app.services.auth_service import AuthService
from app.services.cart_service import CartService
from app.services.order_service import OrderService

POSTGRES_TEST_URL = os.environ.get("POSTGRES_TEST_URL", "").strip()
DATA_DIR = Path(__file__).resolve().parents[3] / "data"


@pytest.mark.skipif(
    not POSTGRES_TEST_URL.startswith("postgresql"),
    reason="Set POSTGRES_TEST_URL to a live PostgreSQL 16 URL to run concurrency verification.",
)
def test_parallel_place_order_consumes_confirmation_exactly_once() -> None:
    engine = create_engine(POSTGRES_TEST_URL, pool_size=8, max_overflow=8, pool_pre_ping=True, future=True)
    Base.metadata.create_all(bind=engine)
    Session = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)
    clock = FixedClock(datetime(2026, 12, 22, 19, 30, tzinfo=IST))

    try:
        with Session() as db:
            seed_database(db, data_dir=DATA_DIR)
            token = AuthService(db).create_eval_token(
                EvalTokenRequest(diet="jain", allergens=[], city="Bengaluru", budget=1000)
            ).token
            user_id = decode_access_token(token)["sub"]
            CartService(db, clock=clock).add_item(user_id, dish_id="D0003", quantity=1)
            preview = OrderService(db, clock=clock).preview_order(user_id)
            confirmation_id = preview.confirmation_id

        def attempt_place(_: int) -> tuple[str, str]:
            with Session() as db:
                try:
                    order = OrderService(db, clock=clock).place_order(
                        user_id, confirmation_id=confirmation_id
                    )
                    return ("placed", order.id)
                except ConflictError as exc:
                    db.rollback()
                    return ("conflict", exc.code)
                except Exception as exc:
                    db.rollback()
                    return ("error", f"{type(exc).__name__}:{exc}")

        with ThreadPoolExecutor(max_workers=6) as pool:
            outcomes = list(pool.map(attempt_place, range(6)))

        placed = [o for o in outcomes if o[0] == "placed"]
        conflicts = [o for o in outcomes if o[0] == "conflict"]
        assert len(placed) == 1, f"Expected exactly 1 placed order, got outcomes={outcomes}"
        assert len(conflicts) == 5, f"Expected 5 conflict rejections, got outcomes={outcomes}"

        with Session() as db:
            count = db.scalar(select(func.count(Order.id)).where(Order.user_id == user_id)) or 0
            assert count == 1
    finally:
        engine.dispose()
