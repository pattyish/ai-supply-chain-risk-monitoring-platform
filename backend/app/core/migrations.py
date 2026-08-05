"""Runs Alembic migrations programmatically on startup, so `uvicorn app.main:app`
stays the only command needed for local dev - no separate `alembic upgrade
head` step to remember. Fine for a demo-scale app; a real deployment would
run this as a separate release step instead of inside the app process.
"""

from __future__ import annotations

import logging
from pathlib import Path

from alembic import command
from alembic.config import Config

logger = logging.getLogger("signalone.migrations")

BACKEND_ROOT = Path(__file__).resolve().parent.parent.parent


def run_migrations() -> None:
    cfg = Config(str(BACKEND_ROOT / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND_ROOT / "migrations"))
    command.upgrade(cfg, "head")
    logger.info("alembic migrations up to date")
