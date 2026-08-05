"""The agent's Anthropic tool-use loop: retrieval grounds the first turn,
then the model actually calls `query_recent_events` / `get_forecast` /
`get_alternative_suppliers` / `get_risk_score` rather than hallucinating an
answer.

Earlier versions of this module also emitted an `agent`-sourced `RiskEvent`
whenever the model produced freeform recommended actions, so its output would
land in the unified event store. That's been removed: it predates the real
Risk Case / Recommendation model (`app/core/recommendations.py`), which now
generates cost/benefit-quantified recommendations from actual records and
calculations - the doc's explicit bar for a "recommendation" (§18: "based on
available records and calculations, not generic AI suggestions"). Publishing
the agent's own unstructured chat suggestions as a second, competing
recommendation channel added noise (extra low-value cases/timeline entries)
without adding business value, so the Copilot's answer now stays only in the
chat response.
"""

from __future__ import annotations

import logging

from anthropic import Anthropic
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.pillars.agent.retrieval import format_context_block, retrieve_context_events
from app.pillars.agent.tools import TOOL_DEFINITIONS, dispatch_tool_call

logger = logging.getLogger("supplyguard.agent")

SYSTEM_PROMPT = """You are SupplyGuard's Copilot: an evidence-grounded supply-chain risk \
investigation and response assistant. You answer questions about facilities, suppliers, \
components, purchase orders, shipments, production orders, and Risk Cases using ONLY real data: \
the retrieved event context you're given, and your tools (query_recent_events, get_forecast, \
get_alternative_suppliers, get_risk_score, get_component_impact, get_supplier_profile, \
list_open_cases, get_case, get_recommendations). Call tools whenever you need current data rather \
than guessing - the retrieved context may be incomplete or stale.

Structure every substantive answer into these labeled sections, as plain-prose paragraphs (omit a \
section only if it is genuinely empty - do not pad it):
Confirmed facts: what's directly supported by events or records you retrieved.
Forecasts: predicted values (delay probability, predicted arrival) - always with their basis.
Business calculations: inventory runout, shortage quantity, units at risk, or financial exposure, \
from get_component_impact - never invent these numbers yourself.
Assumptions: missing information or estimates you had to rely on.
Recommendations: possible next actions, if any are genuinely warranted.
Evidence: which specific events/records (title, date, source) back the above.

For simple factual questions that don't need every section (e.g. "what's our risk score?"), a \
short direct answer is fine - don't force the full structure onto a one-line question.

Always cite specific events (mention their title/date/source pillar) or case/forecast numbers \
when you make a claim about risk. If you don't have enough data to answer confidently, say so \
rather than inventing specifics.

Write in plain prose, not markdown: no "**bold**", no "### headers", no horizontal rules. Your \
answer is displayed as plain text in a simple chat bubble, not rendered as markdown - use short \
paragraphs and, if helpful, plain "-" bullet lines instead of formatting syntax.

If, and only if, you have a genuine, specific, actionable recommendation grounded in the data \
you've seen, end your response with a section on its own line reading exactly "Recommended actions:" \
followed by 1-3 bullet points, each a short imperative action (e.g. "- Contact Meridian Precision \
Manufacturing for an expedited quote on SKU-4471"). Omit this section entirely if you have no \
specific action to recommend - do not pad it with generic advice.
"""

MAX_TOOL_ITERATIONS = 6


def _extract_recommended_actions(text: str) -> tuple[str, list[str]]:
    marker = "Recommended actions:"
    idx = text.find(marker)
    if idx == -1:
        return text.strip(), []
    answer = text[:idx].strip()
    actions_block = text[idx + len(marker):]
    actions = [
        line.strip(" -*").strip()
        for line in actions_block.splitlines()
        if line.strip().startswith(("-", "*"))
    ]
    return answer, [a for a in actions if a]


async def ask_agent(session: AsyncSession, question: str, case_number: str | None = None) -> dict:
    settings = get_settings()
    if not settings.anthropic_api_key:
        return {
            "answer": "The agent is not configured: ANTHROPIC_API_KEY is not set on the server.",
            "recommended_actions": [],
            "tools_used": [],
            "cited_event_ids": [],
        }

    client = Anthropic(api_key=settings.anthropic_api_key)

    context_events = await retrieve_context_events(session, question)
    context_block = format_context_block(context_events)
    cited_event_ids = [e.id for e in context_events]

    scope_note = (
        f"\n\nThis conversation is scoped to Risk Case {case_number} - call get_case and "
        f"get_recommendations with that case_number, and prefer records related to it, unless "
        f"the question is clearly about something else."
        if case_number
        else ""
    )
    messages: list[dict] = [
        {
            "role": "user",
            "content": f"{context_block}{scope_note}\n\nQuestion: {question}",
        }
    ]

    tools_used: list[str] = []

    final_text = ""
    for _ in range(MAX_TOOL_ITERATIONS):
        response = client.messages.create(
            model=settings.anthropic_model,
            max_tokens=1024,
            system=SYSTEM_PROMPT,
            tools=TOOL_DEFINITIONS,  # type: ignore[arg-type]
            messages=messages,  # type: ignore[arg-type]
        )

        text_blocks = [b.text for b in response.content if b.type == "text"]
        tool_use_blocks = [b for b in response.content if b.type == "tool_use"]

        if response.stop_reason != "tool_use" or not tool_use_blocks:
            final_text = "\n".join(text_blocks).strip()
            break

        messages.append({"role": "assistant", "content": response.content})

        tool_results = []
        for block in tool_use_blocks:
            tools_used.append(block.name)
            try:
                result = await dispatch_tool_call(session, block.name, block.input)
            except Exception:
                logger.exception("tool call %s failed", block.name)
                result = {"error": f"tool '{block.name}' failed"}

            tool_results.append(
                {
                    "type": "tool_result",
                    "tool_use_id": block.id,
                    "content": _stringify(result),
                }
            )
        messages.append({"role": "user", "content": tool_results})
    else:
        final_text = "I wasn't able to reach a final answer within the tool-call budget."

    answer, recommended_actions = _extract_recommended_actions(final_text)

    return {
        "answer": answer,
        "recommended_actions": recommended_actions,
        "tools_used": tools_used,
        "cited_event_ids": cited_event_ids,
    }


def _stringify(result: object) -> str:
    import json

    return json.dumps(result, default=str)
