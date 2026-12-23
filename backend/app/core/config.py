"""Environment-based application settings with documented commerce defaults."""

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


DEFAULT_ROOT_DIR = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    """Typed configuration loaded from environment variables or `.env`."""

    model_config = SettingsConfigDict(
        env_file=str(DEFAULT_ROOT_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    # Application
    app_env: str = "development"
    app_name: str = "Twiggy Genie"
    debug: bool = False
    log_level: str = "INFO"
    allowed_origins: str = "http://localhost:5173,http://127.0.0.1:5173"
    allowed_origin_regex: str = ""

    # Database
    database_url: str = "sqlite:///./twiggy_genie.db"
    db_pool_size: int = 10
    db_max_overflow: int = 20

    # Optional Redis
    redis_url: str = ""

    # Auth / JWT
    jwt_secret_key: str = "dev-insecure-change-me-in-production-min-32-chars!"
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 1440

    # Rate limits
    eval_token_rate_limit_per_minute: int = 120
    api_rate_limit_per_minute: int = 240

    # Documented commerce & delivery defaults
    delivery_fee_inr: int = Field(default=29, ge=0)
    delivery_speed_kmh: float = Field(default=25.0, gt=0)
    max_delivery_distance_km: float = Field(default=50.0, gt=0)
    confirmation_ttl_seconds: int = Field(default=300, gt=0)
    high_value_threshold_inr: int = Field(default=2000, gt=0)
    max_item_quantity: int = Field(default=50, ge=1)

    # Order simulator
    enable_order_simulator: bool = False
    order_simulator_step_seconds: float = Field(default=15.0, gt=0)

    # LLM config
    llm_provider: Literal["gemini", "groq"] = "gemini"
    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.5-flash"
    groq_api_key: str = ""
    groq_model: str = "llama-3.3-70b-versatile"

    # Data directory
    data_dir: str = str(DEFAULT_ROOT_DIR / "data")

    @property
    def cors_origins(self) -> list[str]:
        """Return parsed CORS allowlist."""
        return [o.strip() for o in self.allowed_origins.split(",") if o.strip()]

    @property
    def resolved_data_dir(self) -> Path:
        """Resolve data directory relative to repo root if not absolute."""
        p = Path(self.data_dir)
        return p if p.is_absolute() else (DEFAULT_ROOT_DIR / p).resolve()

    @property
    def is_sqlite(self) -> bool:
        return self.database_url.startswith("sqlite")

    @property
    def normalized_database_url(self) -> str:
        """Normalize Postgres/Supabase URLs for psycopg3 and enforce SSL on Supabase hosts.

        Never log the returned value because it may contain database credentials.
        """
        url = self.database_url.strip()
        if url.startswith("postgres://"):
            url = "postgresql+psycopg://" + url[len("postgres://") :]
        elif url.startswith("postgresql://"):
            url = "postgresql+psycopg://" + url[len("postgresql://") :]

        is_supabase = "supabase.co" in url or "pooler.supabase.com" in url
        if is_supabase and "sslmode=" not in url:
            sep = "&" if "?" in url else "?"
            url = f"{url}{sep}sslmode=require"
        return url


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached settings instance."""
    return Settings()
