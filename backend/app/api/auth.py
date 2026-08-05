"""POST /auth/login - real per-user login (see app/core/auth.py); GET
/auth/me - who the current bearer token belongs to, so the frontend can show
a real name/role in the header instead of a generic "demo" identity.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import authenticate, create_session, require_token
from app.core.db import get_session
from app.models.users import User

router = APIRouter(prefix="/auth", tags=["auth"])


class LoginRequest(BaseModel):
    email: str
    password: str


class LoginResponse(BaseModel):
    token: str


class MeResponse(BaseModel):
    id: int
    name: str
    email: str
    role: str


@router.post("/login", response_model=LoginResponse)
async def login(request: LoginRequest, session: AsyncSession = Depends(get_session)) -> LoginResponse:
    user = await authenticate(session, request.email, request.password)
    if user is None:
        raise HTTPException(status_code=401, detail="invalid email or password")
    token = await create_session(session, user)
    return LoginResponse(token=token)


@router.get("/me", response_model=MeResponse)
async def me(user: User = Depends(require_token)) -> MeResponse:
    return MeResponse(id=user.id, name=user.name, email=user.email, role=user.role)
