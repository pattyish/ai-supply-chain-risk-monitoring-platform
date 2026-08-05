"""The ONE unified event schema every pillar emits into.

Every signal produced anywhere in SignalOne - a vision anomaly, an NLP-extracted
news risk, a forecasting threshold breach, or an agent recommendation - is
represented as a `RiskEvent`. There is no per-pillar schema. The frontend, the
`/metrics` endpoint, and the agent's retrieval tool all read from this single
shape. Do not add a parallel/private schema for a new pillar - extend this one
(via `entity_type`/`raw_payload`) instead.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import Any, Literal

from pydantic import BaseModel, Field

SourcePillar = Literal["vision", "nlp", "forecasting", "agent"]
EntityType = Literal["facility", "supplier", "shipment", "sku", "lane"]
Severity = Literal["info", "warning", "critical"]

SEVERITY_WEIGHT: dict[str, int] = {"info": 1, "warning": 5, "critical": 10}


class RiskEvent(BaseModel):
    """A single unified risk signal, regardless of which pillar produced it."""

    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    source_pillar: SourcePillar
    entity_type: EntityType
    entity_id: str
    entity_name: str
    severity: Severity
    title: str
    description: str
    confidence: float = Field(ge=0.0, le=1.0)
    raw_payload: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))


class RiskEventCreate(BaseModel):
    """Payload shape pillars use to submit a new event (id/created_at are server-assigned)."""

    source_pillar: SourcePillar
    entity_type: EntityType
    entity_id: str
    entity_name: str
    severity: Severity
    title: str
    description: str
    confidence: float = Field(ge=0.0, le=1.0)
    raw_payload: dict[str, Any] = Field(default_factory=dict)
