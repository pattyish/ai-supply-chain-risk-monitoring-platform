"""Real user accounts (replacing the old single shared demo login) and an
opaque bearer-token session table. Deliberately not JWT: a random token row
we can look up and revoke is simpler to reason about for a demo-scale app and
avoids adding a signing-key/claims dependency.
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base

UserRole = str  # Literal mirrored in app/core/roles.py to avoid import cycles

ROLE_ADMINISTRATOR = "administrator"
ROLE_SUPPLY_CHAIN_MANAGER = "supply_chain_manager"
ROLE_PROCUREMENT_MANAGER = "procurement_manager"
ROLE_PRODUCTION_PLANNER = "production_planner"
ROLE_COMPLIANCE_ANALYST = "compliance_analyst"
ROLE_EXECUTIVE = "executive"

ALL_ROLES = (
    ROLE_ADMINISTRATOR,
    ROLE_SUPPLY_CHAIN_MANAGER,
    ROLE_PROCUREMENT_MANAGER,
    ROLE_PRODUCTION_PLANNER,
    ROLE_COMPLIANCE_ANALYST,
    ROLE_EXECUTIVE,
)


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(128))
    email: Mapped[str] = mapped_column(String(256), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(256))
    role: Mapped[str] = mapped_column(String(32), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))

    sessions: Mapped[list[UserSession]] = relationship(back_populates="user", cascade="all, delete-orphan")


class UserSession(Base):
    __tablename__ = "user_sessions"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    token: Mapped[str] = mapped_column(String(128), unique=True, index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))

    user: Mapped[User] = relationship(back_populates="sessions")
