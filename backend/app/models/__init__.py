"""Import every model module so `Base.metadata` (used by `create_all` and
Alembic's autogenerate) always sees the full schema regardless of which
module happens to be imported first elsewhere in the app.
"""

from __future__ import annotations

from app.models import cases as cases  # noqa: F401
from app.models import events as events  # noqa: F401
from app.models import forecasts as forecasts  # noqa: F401
from app.models import supply_chain as supply_chain  # noqa: F401
from app.models import users as users  # noqa: F401
from app.models.base import Base

__all__ = ["Base"]
