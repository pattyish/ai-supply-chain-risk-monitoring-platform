"""Real per-user login: passwords are bcrypt-hashed (via the `bcrypt` package
directly - passlib's bcrypt backend detection is broken against modern
bcrypt>=4.1 releases, which dropped the `__about__` attribute passlib probes
for), and a successful login issues a random opaque bearer token persisted in
`UserSession` (not a JWT - a lookup-able, revocable row is simpler to reason
about at this scale and avoids adding a signing-key dependency). Every
protected route resolves the token back to a `User` via `require_token`, so
timeline entries and case ownership can record a real actor instead of a
generic "demo" identity.
"""

from __future__ import annotations

import secrets
from datetime import UTC, datetime, timedelta

import bcrypt
from fastapi import Depends, Header, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import get_session
from app.models.users import User, UserSession

SESSION_TTL = timedelta(days=7)


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verify_password(password: str, password_hash: str) -> bool:
    return bcrypt.checkpw(password.encode("utf-8"), password_hash.encode("utf-8"))


async def authenticate(session: AsyncSession, email: str, password: str) -> User | None:
    user = (await session.execute(select(User).where(User.email == email))).scalar_one_or_none()
    if user is None or not verify_password(password, user.password_hash):
        return None
    return user


async def create_session(session: AsyncSession, user: User) -> str:
    token = secrets.token_urlsafe(32)
    now = datetime.now(UTC)
    session.add(UserSession(token=token, user_id=user.id, created_at=now, expires_at=now + SESSION_TTL))
    await session.commit()
    return token


async def get_user_for_token(session: AsyncSession, token: str) -> User | None:
    stmt = select(UserSession).where(UserSession.token == token)
    row = (await session.execute(stmt)).scalar_one_or_none()
    if row is None:
        return None
    # SQLite has no native tz-aware storage, so `DateTime(timezone=True)`
    # columns round-trip as naive datetimes - treat a naive value as UTC
    # rather than letting the comparison below raise a TypeError.
    expires_at = row.expires_at if row.expires_at.tzinfo else row.expires_at.replace(tzinfo=UTC)
    if expires_at < datetime.now(UTC):
        return None
    return await session.get(User, row.user_id)


async def require_token(
    authorization: str | None = Header(default=None),
    session: AsyncSession = Depends(get_session),
) -> User:
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="invalid or missing credentials")
    user = await get_user_for_token(session, authorization[7:])
    if user is None:
        raise HTTPException(status_code=401, detail="invalid or expired session")
    return user


async def get_user_for_ws_token(session: AsyncSession, token: str | None) -> User | None:
    if not token:
        return None
    return await get_user_for_token(session, token)
