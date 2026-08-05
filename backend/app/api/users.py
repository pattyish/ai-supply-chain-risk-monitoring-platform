"""GET /users - list of accounts, used to populate the case-owner assignment
dropdown (doc §30's roles)."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import require_token
from app.core.db import get_session
from app.models.users import User
from app.schemas.users import UserSummary

router = APIRouter(prefix="/users", tags=["users"], dependencies=[Depends(require_token)])


@router.get("", response_model=list[UserSummary])
async def list_users(session: AsyncSession = Depends(get_session)) -> list[UserSummary]:
    rows = (await session.execute(select(User).order_by(User.name))).scalars().all()
    return [UserSummary.model_validate(row) for row in rows]
