"""POST /agent/ask - natural-language question in, agent's answer +
recommended actions + which tools/events it used out (so the demo can show
its reasoning if asked). An optional `case_number` scopes the conversation to
one Risk Case, for the case-detail page's Copilot panel."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import require_token
from app.core.db import get_session
from app.pillars.agent.agent import ask_agent

router = APIRouter(prefix="/agent", tags=["agent"], dependencies=[Depends(require_token)])


class AskRequest(BaseModel):
    question: str
    case_number: str | None = None


class AskResponse(BaseModel):
    answer: str
    recommended_actions: list[str]
    tools_used: list[str]
    cited_event_ids: list[str]


@router.post("/ask", response_model=AskResponse)
async def ask(request: AskRequest, session: AsyncSession = Depends(get_session)) -> AskResponse:
    result = await ask_agent(session, request.question, case_number=request.case_number)
    return AskResponse(**result)
