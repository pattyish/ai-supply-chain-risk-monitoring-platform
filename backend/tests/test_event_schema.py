from __future__ import annotations

import pytest
from pydantic import ValidationError

from app.core.event_schema import RiskEvent, RiskEventCreate


def test_risk_event_accepts_valid_payload():
    event = RiskEvent(
        source_pillar="nlp",
        entity_type="sku",
        entity_id="SKU-4471",
        entity_name="Industrial Sensor Module X1",
        severity="warning",
        title="Delay risk elevated",
        description="Forecast crossed warning threshold.",
        confidence=0.8,
        raw_payload={"forecast_delay_days": 11.2},
    )
    assert event.id
    assert event.created_at is not None
    assert event.severity == "warning"


def test_risk_event_rejects_invalid_severity():
    with pytest.raises(ValidationError):
        RiskEvent(
            source_pillar="nlp",
            entity_type="sku",
            entity_id="SKU-4471",
            entity_name="x",
            severity="catastrophic",  # not a valid Severity literal
            title="x",
            description="x",
            confidence=0.5,
        )


def test_risk_event_rejects_invalid_source_pillar():
    with pytest.raises(ValidationError):
        RiskEvent(
            source_pillar="blockchain",  # not a valid SourcePillar literal
            entity_type="sku",
            entity_id="SKU-4471",
            entity_name="x",
            severity="info",
            title="x",
            description="x",
            confidence=0.5,
        )


@pytest.mark.parametrize("confidence", [-0.1, 1.1, 2.0])
def test_risk_event_rejects_out_of_range_confidence(confidence):
    with pytest.raises(ValidationError):
        RiskEvent(
            source_pillar="vision",
            entity_type="facility",
            entity_id="FAC-LAX",
            entity_name="x",
            severity="info",
            title="x",
            description="x",
            confidence=confidence,
        )


def test_risk_event_create_has_no_server_assigned_fields():
    payload = RiskEventCreate(
        source_pillar="forecasting",
        entity_type="lane",
        entity_id="LANE-CN-LAX",
        entity_name="Shanghai -> LA",
        severity="critical",
        title="x",
        description="x",
        confidence=0.9,
    )
    # id/created_at are only assigned once promoted to a full RiskEvent by the bus.
    assert not hasattr(payload, "id")
    assert not hasattr(payload, "created_at")

    event = RiskEvent(**payload.model_dump())
    assert event.id and event.created_at
