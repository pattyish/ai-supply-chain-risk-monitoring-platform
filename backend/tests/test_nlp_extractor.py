from __future__ import annotations

import json
from types import SimpleNamespace
from unittest.mock import MagicMock

from app.pillars.nlp.extractor import extract_risk_signal
from app.pillars.nlp.ingest import Article


def _fake_client(response_text: str) -> MagicMock:
    client = MagicMock()
    text_block = SimpleNamespace(type="text", text=response_text)
    client.messages.create.return_value = SimpleNamespace(content=[text_block])
    return client


def _article(title="Port strike halts cargo", summary="Workers walk out at major container port.") -> Article:
    return Article(
        source_name="gCaptain", source_url="https://gcaptain.com/feed/",
        title=title, link="https://gcaptain.com/some-article", summary=summary,
    )


def test_extract_risk_signal_returns_event_when_relevant():
    payload = {
        "is_risk_relevant": True,
        "entity_type": "lane",
        "entity_name": "Port of Los Angeles",
        "severity": "critical",
        "title": "Port strike halts cargo at LA",
        "summary": "A labor strike has halted container operations, expected multi-day delays.",
        "confidence": 0.88,
    }
    client = _fake_client(json.dumps(payload))

    result = extract_risk_signal(_article(), client=client)

    assert result.is_risk_relevant is True
    assert result.event is not None
    assert result.event.source_pillar == "nlp"
    assert result.event.entity_type == "lane"
    assert result.event.entity_id == "PORT-OF-LOS-ANGELES"
    assert result.event.severity == "critical"
    assert 0.0 <= result.event.confidence <= 1.0


def test_extract_risk_signal_returns_none_when_not_relevant():
    payload = {
        "is_risk_relevant": False,
        "entity_type": "supplier",
        "entity_name": "n/a",
        "severity": "info",
        "title": "n/a",
        "summary": "n/a",
        "confidence": 0.1,
    }
    client = _fake_client(json.dumps(payload))

    result = extract_risk_signal(_article(), client=client)

    assert result.is_risk_relevant is False
    assert result.event is None


def test_extract_risk_signal_handles_malformed_json_gracefully():
    client = _fake_client("not json at all, oops")

    result = extract_risk_signal(_article(), client=client)

    assert result.is_risk_relevant is False
    assert result.event is None


def test_extract_risk_signal_clamps_invalid_severity_and_entity_type():
    payload = {
        "is_risk_relevant": True,
        "entity_type": "spaceship",  # invalid, should be clamped
        "entity_name": "Somewhere",
        "severity": "apocalyptic",  # invalid, should be clamped
        "title": "x",
        "summary": "x",
        "confidence": 1.5,  # out of range, should be clamped to 1.0
    }
    client = _fake_client(json.dumps(payload))

    result = extract_risk_signal(_article(), client=client)

    assert result.event is not None
    assert result.event.entity_type == "supplier"
    assert result.event.severity == "info"
    assert result.event.confidence == 1.0
