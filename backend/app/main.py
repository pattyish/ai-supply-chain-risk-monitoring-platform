"""FastAPI app entrypoint. Owns the lifespan: init DB, seed demo data if
empty, start the event bus + heartbeat + all pillar background runners.
"""

from __future__ import annotations

import asyncio
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import agent as agent_api
from app.api import auth as auth_api
from app.api import cases as cases_api
from app.api import components as components_api
from app.api import events as events_api
from app.api import inventory as inventory_api
from app.api import metrics as metrics_api
from app.api import production as production_api
from app.api import purchase_orders as purchase_orders_api
from app.api import shipments as shipments_api
from app.api import suppliers as suppliers_api
from app.api import users as users_api
from app.api import ws as ws_api
from app.config import get_settings
from app.core.event_bus import event_bus
from app.core.pillar_status import pillar_status_tracker
from app.pillars.forecasting.macro_conditions import run_macro_conditions_forever
from app.pillars.forecasting.runner import run_forecasting_pillar_forever
from app.pillars.nlp.runner import run_nlp_pillar_forever
from app.pillars.vision.runner import run_vision_pillar_forever
from app.seed.seed_demo_data import seed_if_empty

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
logger = logging.getLogger("supplyguard.main")

HEARTBEAT_INTERVAL_SECONDS = 15

_background_tasks: list[asyncio.Task] = []


async def _heartbeat_forever() -> None:
    pillar_status_tracker.set("data_infra", "online", "event bus + db healthy")
    while True:
        await event_bus.broadcast_heartbeat()
        await asyncio.sleep(HEARTBEAT_INTERVAL_SECONDS)


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("SupplyGuard backend starting up")
    # seed_if_empty() runs `alembic upgrade head` itself (see app/core/migrations.py)
    # before checking whether seeding is needed, so schema migrations always
    # run on startup even if the demo data is already seeded.
    inserted = await seed_if_empty()
    logger.info("seed check complete (%s new rows)", inserted)

    event_bus.start()
    pillar_status_tracker.set("agent", "online", "ready to answer questions")

    _background_tasks.append(asyncio.create_task(_heartbeat_forever()))
    _background_tasks.append(asyncio.create_task(run_nlp_pillar_forever()))
    _background_tasks.append(asyncio.create_task(run_forecasting_pillar_forever()))
    _background_tasks.append(asyncio.create_task(run_vision_pillar_forever()))
    _background_tasks.append(asyncio.create_task(run_macro_conditions_forever()))

    yield

    logger.info("SupplyGuard backend shutting down")
    for task in _background_tasks:
        task.cancel()
    await event_bus.stop()


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(title=settings.app_name, lifespan=lifespan)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(auth_api.router)
    app.include_router(events_api.router)
    app.include_router(metrics_api.router)
    app.include_router(agent_api.router)
    app.include_router(ws_api.router)
    app.include_router(suppliers_api.router)
    app.include_router(components_api.router)
    app.include_router(purchase_orders_api.router)
    app.include_router(shipments_api.router)
    app.include_router(inventory_api.router)
    app.include_router(production_api.router)
    app.include_router(cases_api.router)
    app.include_router(users_api.router)

    @app.get("/health")
    async def health() -> dict:
        return {"status": "ok", "app": settings.app_name}

    return app


app = create_app()
