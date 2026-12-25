"""Unit tests for Supabase DATABASE_URL normalization and default-deny RLS migration."""

from pathlib import Path

from app.core.config import Settings
from app.db.base import Base
import app.models  # noqa: F401


def test_normalized_database_url_supabase_and_schemes() -> None:
    s1 = Settings(database_url="postgres://user:pass@db.example.supabase.co:5432/postgres")
    assert s1.normalized_database_url.startswith("postgresql+psycopg://")
    assert "sslmode=require" in s1.normalized_database_url

    s2 = Settings(database_url="postgresql://user:pass@aws-0-ap-south-1.pooler.supabase.com:6543/postgres")
    assert s2.normalized_database_url.startswith("postgresql+psycopg://")
    assert "sslmode=require" in s2.normalized_database_url

    # Already has sslmode=verify-full -> preserved unchanged
    s3 = Settings(database_url="postgresql://user:pass@db.example.supabase.co:5432/postgres?sslmode=verify-full")
    assert s3.normalized_database_url.count("sslmode=") == 1
    assert "sslmode=verify-full" in s3.normalized_database_url

    # SQLite unaffected
    s4 = Settings(database_url="sqlite:///./twiggy_genie.db")
    assert s4.normalized_database_url == "sqlite:///./twiggy_genie.db"


def test_rls_migration_covers_all_models_with_zero_public_policies() -> None:
    mig_dir = Path(__file__).resolve().parents[2] / "alembic" / "versions"
    mig_0002 = mig_dir / "0002_enable_rls_all_tables.py"
    mig_0004 = mig_dir / "0004_group_orders.py"
    source_0002 = mig_0002.read_text(encoding="utf-8")
    source_0004 = mig_0004.read_text(encoding="utf-8")

    # Import APP_TABLES cleanly without running Alembic online
    import importlib.util

    spec = importlib.util.spec_from_file_location("mig_0002", mig_0002)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)

    covered_tables = set(mod.APP_TABLES) | {"group_orders", "group_order_items"}
    model_tables = set(Base.metadata.tables.keys())
    assert covered_tables == model_tables
    assert len(model_tables) == 19
    assert "ENABLE ROW LEVEL SECURITY" in source_0002
    assert 'ALTER TABLE "group_orders" ENABLE ROW LEVEL SECURITY' in source_0004
    assert 'ALTER TABLE "group_order_items" ENABLE ROW LEVEL SECURITY' in source_0004
    assert "FORCE ROW LEVEL SECURITY" not in source_0002
    assert "CREATE POLICY" not in source_0002.upper()
    assert "CREATE POLICY" not in source_0004.upper()
