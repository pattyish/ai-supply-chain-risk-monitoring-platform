"""Shared SQLAlchemy declarative base - every model in `app/models/*` maps
onto this one `Base` so Alembic's autogenerate and `create_all` see the full
schema regardless of which module happens to import first.
"""

from __future__ import annotations

from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    pass
