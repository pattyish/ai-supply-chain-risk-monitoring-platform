"""LLM-prompted structured risk extraction over real news articles. No
custom-trained NER/classifier - a strict JSON-only system prompt does the
extraction, per project scope.
"""

from __future__ import annotations

import json
import logging
import re

from anthropic import Anthropic

from app.config import get_settings
from app.core.event_schema import EntityType, RiskEventCreate, Severity
from app.pillars.nlp.ingest import Article

logger = logging.getLogger("signalone.nlp.extractor")

SYSTEM_PROMPT = """You are a supply-chain risk analyst. You will be given a single \
news article (title + summary). Decide whether it describes a genuine supply-chain \
risk signal: a disruption, delay, shortage, regulatory action, labor action, weather \
event, geopolitical event, or safety incident that could plausibly affect a company's \
supply chain, logistics, manufacturing, or shipping operations.

Respond with ONLY a single JSON object (no markdown fences, no prose before or after) \
matching exactly this shape:

{
  "is_risk_relevant": boolean,
  "entity_type": one of "facility" | "supplier" | "shipment" | "sku" | "lane",
  "entity_name": string (the company, port, region, or lane the risk concerns - be specific),
  "severity": one of "info" | "warning" | "critical",
  "title": string (<=100 chars, a short headline for this risk signal),
  "summary": string (2-3 sentences explaining the risk and why it matters),
  "confidence": number between 0 and 1 (your confidence this is a real, current, \
specific risk signal, not speculation or old news)
}

If the article is not supply-chain risk relevant, set is_risk_relevant to false and \
you may leave other fields as reasonable placeholders - it will be discarded either way.

Guidance on entity_type: use "lane" for port/shipping-route/geographic disruptions, \
"supplier" for a specific company's operational trouble, "facility" for a specific \
plant/warehouse/port incident, "shipment" only if a specific shipment is named, "sku" \
only if a specific product/component is named. Prefer "lane" or "supplier" when unsure.
"""


def _slugify(text: str) -> str:
    slug = re.sub(r"[^a-zA-Z0-9]+", "-", text.strip()).strip("-").upper()
    return slug[:64] or "UNKNOWN"


def _strip_html(text: str) -> str:
    return re.sub(r"<[^>]+>", " ", text).strip()


class ExtractionResult:
    def __init__(self, event: RiskEventCreate | None, is_risk_relevant: bool) -> None:
        self.event = event
        self.is_risk_relevant = is_risk_relevant


def extract_risk_signal(article: Article, client: Anthropic | None = None) -> ExtractionResult:
    """Calls the Anthropic API once per article, returning a `RiskEventCreate`
    if (and only if) the model judges the article risk-relevant.
    """
    settings = get_settings()
    client = client or Anthropic(api_key=settings.anthropic_api_key)

    user_content = (
        f"Title: {article.title}\n"
        f"Source: {article.source_name}\n"
        f"Summary: {_strip_html(article.summary)[:2000]}"
    )

    response = client.messages.create(
        model=settings.anthropic_model,
        max_tokens=512,
        system=SYSTEM_PROMPT,
        messages=[{"role": "user", "content": user_content}],
    )

    text = "".join(block.text for block in response.content if block.type == "text").strip()
    try:
        payload = json.loads(text)
    except json.JSONDecodeError:
        logger.warning("extractor returned non-JSON output, skipping article: %r", text[:200])
        return ExtractionResult(None, False)

    if not payload.get("is_risk_relevant"):
        return ExtractionResult(None, False)

    entity_type: EntityType = payload.get("entity_type", "supplier")
    if entity_type not in ("facility", "supplier", "shipment", "sku", "lane"):
        entity_type = "supplier"
    severity: Severity = payload.get("severity", "info")
    if severity not in ("info", "warning", "critical"):
        severity = "info"

    entity_name = str(payload.get("entity_name") or "Unknown entity")[:256]
    confidence = float(payload.get("confidence", 0.5))
    confidence = max(0.0, min(1.0, confidence))

    event = RiskEventCreate(
        source_pillar="nlp",
        entity_type=entity_type,
        entity_id=_slugify(entity_name),
        entity_name=entity_name,
        severity=severity,
        title=str(payload.get("title") or article.title)[:256],
        description=str(payload.get("summary") or article.summary)[:2000],
        confidence=confidence,
        raw_payload={
            "article_title": article.title,
            "article_link": article.link,
            "source_name": article.source_name,
        },
    )
    return ExtractionResult(event, True)
