"""Enable Row Level Security (default-deny) on all tables with zero public policies.

Prevents Supabase's public Data API (anon / authenticated roles) from reading or
writing any table. The Twiggy Genie backend connects exclusively via DATABASE_URL
as the database owner and enforces per-user ownership checks in server code.

Revision ID: 0002_enable_rls_all_tables
Revises: 0001_initial_schema
Create Date: 2026-12-23
"""

from alembic import op
from sqlalchemy import text

revision = "0002_enable_rls_all_tables"
down_revision = "0001_initial_schema"
branch_labels = None
depends_on = None

APP_TABLES: tuple[str, ...] = (
    "users",
    "profiles",
    "addresses",
    "preferences",
    "restaurants",
    "dishes",
    "dish_allergens",
    "dietary_classifications",
    "carts",
    "cart_items",
    "order_confirmations",
    "orders",
    "order_items",
    "order_status_history",
    "conversations",
    "messages",
    "audit_logs",
)


def _existing_public_tables(bind) -> list[str]:  # type: ignore[no-untyped-def]
    rows = bind.execute(
        text(
            "SELECT tablename FROM pg_tables "
            "WHERE schemaname = 'public'"
        )
    ).fetchall()
    existing = {str(r[0]) for r in rows}
    targets = [t for t in APP_TABLES if t in existing]
    if "alembic_version" in existing:
        targets.append("alembic_version")
    return targets


def upgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name != "postgresql":
        return
    for tbl in _existing_public_tables(bind):
        op.execute(text(f'ALTER TABLE public."{tbl}" ENABLE ROW LEVEL SECURITY'))


def downgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name != "postgresql":
        return
    for tbl in _existing_public_tables(bind):
        op.execute(text(f'ALTER TABLE public."{tbl}" DISABLE ROW LEVEL SECURITY'))
