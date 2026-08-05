"""Simple retrieval over the unified event store: a keyword match against
recent events, plus a recency/severity fallback, to ground the agent's first
turn in real data before it decides which tools to call. Not embedding-based -
a SQL LIKE filter + recency ordering is plenty at this scale (see project
scope notes), and it's not the primary path to fresh data anyway; the agent
can (and should) also call `query_recent_events` directly via tool use.
"""

from __future__ import annotations

import re
from datetime import UTC, datetime, timedelta

from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.events import RiskEventORM

STOPWORDS = {
    "the", "a", "an", "is", "are", "why", "what", "which", "who", "how",
    "at", "in", "on", "of", "to", "for", "and", "or", "risk", "about",
    "does", "do", "this", "that", "with", "recent", "current",
}

RETRIEVAL_LOOKBACK_DAYS = 14
MAX_RETRIEVED_EVENTS = 12


def _extract_keywords(question: str) -> list[str]:
    tokens = re.findall(r"[A-Za-z0-9\-]+", question)
    return [t for t in tokens if t.lower() not in STOPWORDS and len(t) > 2]


async def retrieve_context_events(session: AsyncSession, question: str) -> list[RiskEventORM]:
    cutoff = datetime.now(UTC) - timedelta(days=RETRIEVAL_LOOKBACK_DAYS)
    keywords = _extract_keywords(question)

    matched: list[RiskEventORM] = []
    if keywords:
        like_clauses = []
        for kw in keywords:
            pattern = f"%{kw}%"
            like_clauses.append(RiskEventORM.entity_name.ilike(pattern))
            like_clauses.append(RiskEventORM.entity_id.ilike(pattern))
            like_clauses.append(RiskEventORM.title.ilike(pattern))
            like_clauses.append(RiskEventORM.description.ilike(pattern))

        stmt = (
            select(RiskEventORM)
            .where(RiskEventORM.created_at >= cutoff, or_(*like_clauses))
            .order_by(RiskEventORM.created_at.desc())
            .limit(MAX_RETRIEVED_EVENTS)
        )
        matched = list((await session.execute(stmt)).scalars().all())

    if len(matched) < MAX_RETRIEVED_EVENTS:
        remaining = MAX_RETRIEVED_EVENTS - len(matched)
        seen_ids = {row.id for row in matched}
        fallback_stmt = (
            select(RiskEventORM)
            .where(RiskEventORM.created_at >= cutoff, RiskEventORM.severity.in_(["warning", "critical"]))
            .order_by(RiskEventORM.created_at.desc())
            .limit(remaining + len(seen_ids))
        )
        for row in (await session.execute(fallback_stmt)).scalars().all():
            if row.id not in seen_ids:
                matched.append(row)
                seen_ids.add(row.id)
            if len(matched) >= MAX_RETRIEVED_EVENTS:
                break

    return matched


def format_context_block(events: list[RiskEventORM]) -> str:
    if not events:
        return "No recent related events found in the unified event store."
    lines = ["Recent related events from the unified event store (most recent first):"]
    for e in events:
        lines.append(
            f"- [{e.created_at.isoformat()}] ({e.source_pillar}/{e.severity}) "
            f"{e.entity_type}:{e.entity_id} \"{e.title}\" - {e.description}"
        )
    return "\n".join(lines)
