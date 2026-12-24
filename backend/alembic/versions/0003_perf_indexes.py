"""Add additive composite indexes for hot order, chat, and menu lookup paths.

Safe and non-destructive: uses IF NOT EXISTS on PostgreSQL and never drops or wipes data.

Revision ID: 0003_perf_indexes
Revises: 0002_enable_rls_all_tables
Create Date: 2026-12-24
"""

from alembic import op
from sqlalchemy import text

revision = "0003_perf_indexes"
down_revision = "0002_enable_rls_all_tables"
branch_labels = None
depends_on = None

INDEXES: tuple[tuple[str, str, str], ...] = (
    ("ix_orders_user_created_at", "orders", "user_id, created_at DESC"),
    ("ix_order_status_history_order_created_at", "order_status_history", "order_id, created_at"),
    ("ix_conversations_user_updated_at", "conversations", "user_id, updated_at DESC"),
    ("ix_messages_conv_created_at", "messages", "conversation_id, created_at"),
    ("ix_dishes_rest_price", "dishes", "restaurant_id, price"),
)


def upgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        for name, table, cols in INDEXES:
            op.execute(text(f"CREATE INDEX IF NOT EXISTS {name} ON public.{table} ({cols})"))
        return
    for name, table, cols in INDEXES:
        op.execute(text(f"CREATE INDEX IF NOT EXISTS {name} ON {table} ({cols})"))


def downgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        for name, _, _ in INDEXES:
            op.execute(text(f"DROP INDEX IF EXISTS public.{name}"))
        return
    for name, _, _ in INDEXES:
        op.execute(text(f"DROP INDEX IF EXISTS {name}"))
