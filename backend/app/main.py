"""FastAPI application entry point for Twiggy Genie (REST API + remote /mcp Streamable HTTP)."""

import asyncio
import logging
import uuid
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import (
    auth,
    cart,
    chat,
    evaluation,
    group_orders,
    health,
    menus,
    orders,
    restaurants,
    suggestions,
    users,
)
from app.core.config import get_settings
from app.core.exceptions import register_exception_handlers
from app.core.logging import configure_logging, correlation_id_ctx
from app.db.base import Base
from app.db.seed import seed_database
from app.db.session import SessionLocal, engine
from app.mcp.server import build_mcp_mount
import app.models  # noqa: F401
from app.workers.order_simulator import run_order_simulator_loop

logger = logging.getLogger(__name__)


def create_app() -> FastAPI:
    settings = get_settings()
    mcp_server, mcp_asgi_app = build_mcp_mount()

    @asynccontextmanager
    async def lifespan(_: FastAPI):
        configure_logging(settings.log_level)

        # Ensure tables exist in dev/SQLite mode; production uses `alembic upgrade head`.
        if settings.is_sqlite or settings.app_env == "development":
            Base.metadata.create_all(bind=engine)
            with SessionLocal() as db:
                stats = seed_database(db)
                logger.info("Startup seed check", extra={"extra_data": stats})

        # Warm static catalog snapshot (restaurants/dishes/allergens only; never carts/orders)
        try:
            from app.core.cache import get_catalog_snapshot

            with SessionLocal() as db:
                snap = get_catalog_snapshot(db)
                logger.info(
                    "Catalog cache warmed",
                    extra={"extra_data": {"restaurants": len(snap.restaurants), "dishes": len(snap.dishes_by_id)}},
                )
        except Exception as exc:  # pragma: no cover - defensive startup guard
            logger.warning("Catalog cache warmup skipped: %s", exc)

        stop_event = asyncio.Event()
        sim_task: asyncio.Task | None = None
        if settings.enable_order_simulator:
            sim_task = asyncio.create_task(run_order_simulator_loop(stop_event))

        async with mcp_server.session_manager.run():
            try:
                yield
            finally:
                if sim_task is not None:
                    stop_event.set()
                    sim_task.cancel()
                    try:
                        await sim_task
                    except asyncio.CancelledError:
                        pass

    app = FastAPI(
        title=f"{settings.app_name} API",
        version="1.0.0",
        description="Production-style AI food-ordering platform with hard backend guardrails and MCP.",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_origin_regex=settings.allowed_origin_regex or None,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.middleware("http")
    async def attach_correlation_id(request: Request, call_next):
        cid = request.headers.get("X-Correlation-ID") or str(uuid.uuid4())
        token = correlation_id_ctx.set(cid)
        try:
            response = await call_next(request)
            response.headers["X-Correlation-ID"] = cid
            return response
        finally:
            correlation_id_ctx.reset(token)

    register_exception_handlers(app)

    app.include_router(health.router)
    app.include_router(auth.router)
    app.include_router(evaluation.router)
    app.include_router(users.router)
    app.include_router(restaurants.router)
    app.include_router(menus.router)
    app.include_router(cart.router)
    app.include_router(orders.router)
    app.include_router(chat.router)
    app.include_router(suggestions.router)
    app.include_router(group_orders.router)

    # Remote Streamable HTTP MCP Server at /mcp (protected by MCPBearerAuthMiddleware)
    app.mount("/mcp", mcp_asgi_app)

    return app


app = create_app()
