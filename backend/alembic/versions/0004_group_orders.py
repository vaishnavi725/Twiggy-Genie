"""Add group_orders and group_order_items tables with default-deny RLS on Postgres.

Revision ID: 0004_group_orders
Revises: 0003_perf_indexes
Create Date: 2026-12-25
"""

from alembic import op
import sqlalchemy as sa

revision = "0004_group_orders"
down_revision = "0003_perf_indexes"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    existing_tables = set(inspector.get_table_names())

    if "group_orders" not in existing_tables:
        op.create_table(
            "group_orders",
            sa.Column("id", sa.String(length=36), primary_key=True, nullable=False),
            sa.Column("share_code", sa.String(length=32), nullable=False, unique=True),
            sa.Column("host_user_id", sa.String(length=36), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
            sa.Column("restaurant_id", sa.String(length=16), sa.ForeignKey("restaurants.id"), nullable=False),
            sa.Column("title", sa.String(length=120), nullable=False, server_default="Group Order"),
            sa.Column("status", sa.String(length=24), nullable=False, server_default="OPEN"),
            sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("locked_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        )
    go_indexes = {idx["name"] for idx in inspector.get_indexes("group_orders")} if "group_orders" in existing_tables else set()
    for idx_name, cols, unique in (
        ("ix_group_orders_share_code", ["share_code"], True),
        ("ix_group_orders_host_user_id", ["host_user_id"], False),
        ("ix_group_orders_restaurant_id", ["restaurant_id"], False),
        ("ix_group_orders_host_status", ["host_user_id", "status"], False),
    ):
        if idx_name not in go_indexes:
            op.create_index(idx_name, "group_orders", cols, unique=unique)

    if "group_order_items" not in existing_tables:
        op.create_table(
            "group_order_items",
            sa.Column("id", sa.String(length=36), primary_key=True, nullable=False),
            sa.Column(
                "group_order_id",
                sa.String(length=36),
                sa.ForeignKey("group_orders.id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column(
                "participant_user_id",
                sa.String(length=36),
                sa.ForeignKey("users.id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column("participant_name", sa.String(length=120), nullable=False),
            sa.Column("dish_id", sa.String(length=16), sa.ForeignKey("dishes.id"), nullable=False),
            sa.Column("dish_name_snapshot", sa.String(length=200), nullable=False),
            sa.Column("unit_price_snapshot", sa.Integer(), nullable=False),
            sa.Column("quantity", sa.Integer(), nullable=False, server_default="1"),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        )
    goi_indexes = (
        {idx["name"] for idx in inspector.get_indexes("group_order_items")}
        if "group_order_items" in existing_tables
        else set()
    )
    for idx_name, cols in (
        ("ix_group_order_items_group_order_id", ["group_order_id"]),
        ("ix_group_order_items_participant_user_id", ["participant_user_id"]),
        ("ix_group_order_items_group_participant", ["group_order_id", "participant_user_id"]),
    ):
        if idx_name not in goi_indexes:
            op.create_index(idx_name, "group_order_items", cols)

    if bind.dialect.name == "postgresql":
        op.execute('ALTER TABLE "group_orders" ENABLE ROW LEVEL SECURITY')
        op.execute('ALTER TABLE "group_order_items" ENABLE ROW LEVEL SECURITY')


def downgrade() -> None:
    op.drop_table("group_order_items")
    op.drop_table("group_orders")
