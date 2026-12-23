"""Order and confirmation persistence repository with atomic row locking."""

from collections import defaultdict

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.commerce import (
    Order,
    OrderConfirmation,
    OrderItem,
    OrderStatusHistory,
)


class OrderRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def create_confirmation(self, conf: OrderConfirmation) -> OrderConfirmation:
        self.db.add(conf)
        self.db.flush()
        return conf

    def get_confirmation_by_token(
        self, token: str, *, for_update: bool = False
    ) -> OrderConfirmation | None:
        stmt = select(OrderConfirmation).where(OrderConfirmation.token == token)
        if for_update:
            stmt = stmt.with_for_update()
        return self.db.scalar(stmt)

    def get_order_by_idempotency_key(self, user_id: str, key: str) -> Order | None:
        return self.db.scalar(
            select(Order).where(Order.user_id == user_id, Order.idempotency_key == key)
        )

    def get_order_by_id(self, order_id: str, *, for_update: bool = False) -> Order | None:
        stmt = select(Order).where(Order.id == order_id)
        if for_update:
            stmt = stmt.with_for_update()
        return self.db.scalar(stmt)

    def list_orders_for_user(self, user_id: str, limit: int = 50) -> list[Order]:
        return list(
            self.db.scalars(
                select(Order)
                .where(Order.user_id == user_id)
                .order_by(Order.created_at.desc())
                .limit(limit)
            ).all()
        )

    def list_active_orders(self) -> list[Order]:
        return list(
            self.db.scalars(
                select(Order).where(
                    Order.status.in_(("PLACED", "ACCEPTED", "PREPARING", "OUT_FOR_DELIVERY"))
                )
            ).all()
        )

    def get_order_items(self, order_id: str) -> list[OrderItem]:
        return list(
            self.db.scalars(select(OrderItem).where(OrderItem.order_id == order_id)).all()
        )

    def get_order_items_map(self, order_ids: list[str]) -> dict[str, list[OrderItem]]:
        if not order_ids:
            return {}
        rows = self.db.scalars(select(OrderItem).where(OrderItem.order_id.in_(order_ids))).all()
        grouped: dict[str, list[OrderItem]] = defaultdict(list)
        for row in rows:
            grouped[row.order_id].append(row)
        return grouped

    def get_status_history(self, order_id: str) -> list[OrderStatusHistory]:
        return list(
            self.db.scalars(
                select(OrderStatusHistory)
                .where(OrderStatusHistory.order_id == order_id)
                .order_by(OrderStatusHistory.created_at.asc(), OrderStatusHistory.id.asc())
            ).all()
        )

    def get_status_history_map(self, order_ids: list[str]) -> dict[str, list[OrderStatusHistory]]:
        if not order_ids:
            return {}
        rows = self.db.scalars(
            select(OrderStatusHistory)
            .where(OrderStatusHistory.order_id.in_(order_ids))
            .order_by(OrderStatusHistory.created_at.asc(), OrderStatusHistory.id.asc())
        ).all()
        grouped: dict[str, list[OrderStatusHistory]] = defaultdict(list)
        for row in rows:
            grouped[row.order_id].append(row)
        return grouped

    def add_status_event(
        self,
        *,
        order_id: str,
        from_status: str | None,
        to_status: str,
        actor: str,
        note: str = "",
    ) -> OrderStatusHistory:
        event = OrderStatusHistory(
            order_id=order_id,
            from_status=from_status,
            to_status=to_status,
            actor=actor,
            note=note,
        )
        self.db.add(event)
        self.db.flush()
        return event
