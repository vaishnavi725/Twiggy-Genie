"""Background order lifecycle simulator: PLACED -> ACCEPTED -> PREPARING -> OUT_FOR_DELIVERY -> DELIVERED."""

import asyncio
import logging

from app.core.config import get_settings
from app.db.session import SessionLocal
from app.guardrails.order import SIMULATOR_NEXT_STATUS
from app.repositories.order_repo import OrderRepository
from app.services.order_service import OrderService

logger = logging.getLogger(__name__)


def advance_active_orders_once() -> int:
    """Advance every active order by one valid lifecycle step. Returns count advanced."""
    advanced = 0
    with SessionLocal() as db:
        repo = OrderRepository(db)
        svc = OrderService(db)
        for order in repo.list_active_orders():
            next_status = SIMULATOR_NEXT_STATUS.get(order.status)
            if not next_status:
                continue
            try:
                svc.transition_status(
                    order.id,
                    to_status=next_status,
                    actor="order_simulator",
                    note=f"Automated simulator transition to {next_status}.",
                )
                advanced += 1
            except Exception as exc:  # pragma: no cover
                logger.warning(f"Simulator skipped order {order.id}: {exc}")
                db.rollback()
    return advanced


async def run_order_simulator_loop(stop_event: asyncio.Event) -> None:
    """Periodically advance active orders until `stop_event` is set."""
    step = get_settings().order_simulator_step_seconds
    logger.info("Order simulator started", extra={"extra_data": {"step_seconds": step}})
    while not stop_event.is_set():
        try:
            await asyncio.wait_for(stop_event.wait(), timeout=step)
        except asyncio.TimeoutError:
            advance_active_orders_once()
