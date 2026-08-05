from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock

import pytest

from app.pillars.forecasting import macro_conditions as mc

ALERT_FEATURE = {
    "properties": {
        "event": "Winter Storm Warning",
        "headline": "Winter Storm Warning issued for Dallas County",
        "severity": "Severe",
        "effective": "2026-01-15T10:00:00-06:00",
    }
}


def _fake_client(features=None, raise_error: bool = False) -> MagicMock:
    client = MagicMock()
    if raise_error:
        client.get = AsyncMock(side_effect=RuntimeError("network down"))
    else:
        response = MagicMock()
        response.raise_for_status = MagicMock()
        response.json.return_value = {"features": features if features is not None else []}
        client.get = AsyncMock(return_value=response)
    return client


@pytest.mark.asyncio
async def test_fetch_active_alerts_returns_features_list():
    client = _fake_client(features=[ALERT_FEATURE])

    features = await mc.fetch_active_alerts(32.7767, -96.7970, client)

    assert features == [ALERT_FEATURE]


@pytest.mark.asyncio
async def test_fetch_active_alerts_returns_empty_list_on_request_failure():
    client = _fake_client(raise_error=True)

    features = await mc.fetch_active_alerts(32.7767, -96.7970, client)

    assert features == []


@pytest.mark.asyncio
async def test_fetch_active_alerts_returns_empty_list_when_features_key_is_wrong_type():
    client = _fake_client(features=None)
    client.get.return_value.json.return_value = {"features": "not-a-list"}

    features = await mc.fetch_active_alerts(32.7767, -96.7970, client)

    assert features == []


def test_parse_feature_builds_macro_signal():
    signal = mc._parse_feature("LANE-MX-DAL", ALERT_FEATURE)

    assert signal is not None
    assert signal.lane_id == "LANE-MX-DAL"
    assert signal.event_type == "Winter Storm Warning"
    assert signal.headline == "Winter Storm Warning issued for Dallas County"
    assert signal.severity == "Severe"
    assert signal.effective_at == "2026-01-15T10:00:00-06:00"


def test_parse_feature_returns_none_for_malformed_feature():
    assert mc._parse_feature("LANE-MX-DAL", {}) is None
    assert mc._parse_feature("LANE-MX-DAL", {"properties": "not-a-dict"}) is None
    assert mc._parse_feature("LANE-MX-DAL", {"properties": {"event": "Winter Storm Warning"}}) is None


@pytest.mark.asyncio
async def test_refresh_all_lanes_populates_and_clears_cache(monkeypatch):
    mc._latest_signal.clear()

    async def fake_fetch_weather(lat, lon, client):
        return [ALERT_FEATURE] if (lat, lon) == mc.LANE_NOAA_POINTS["LANE-MX-DAL"] else []

    async def fake_fetch_port(port_name, client):
        return []

    monkeypatch.setattr(mc, "fetch_active_alerts", fake_fetch_weather)
    monkeypatch.setattr(mc, "fetch_port_activity", fake_fetch_port)

    await mc.refresh_all_lanes(client=MagicMock())

    assert mc.get_latest_signal("LANE-MX-DAL") is not None
    assert mc.get_latest_signal("LANE-MX-DAL").event_type == "Winter Storm Warning"
    assert mc.get_latest_signal("LANE-CN-LAX") is None
    assert mc.get_latest_signal("LANE-VN-ATL") is None


def _port_record(portcalls, date="2026-08-01"):
    return {"date": date, "portname": "Shanghai", "portcalls": portcalls}


def test_detect_congestion_flags_significant_drop():
    records = [_port_record(10), *[_port_record(20) for _ in range(13)]]

    signal = mc._detect_congestion("LANE-CN-LAX", "Shanghai", records)

    assert signal is not None
    assert signal.lane_id == "LANE-CN-LAX"
    assert signal.event_type == "Port Activity Anomaly"
    assert "below" in signal.headline
    assert "Shanghai" in signal.headline


def test_detect_congestion_flags_significant_spike():
    records = [_port_record(40), *[_port_record(20) for _ in range(13)]]

    signal = mc._detect_congestion("LANE-CN-LAX", "Shanghai", records)

    assert signal is not None
    assert "above" in signal.headline


def test_detect_congestion_returns_none_for_normal_variance():
    records = [_port_record(21), *[_port_record(20) for _ in range(13)]]

    assert mc._detect_congestion("LANE-CN-LAX", "Shanghai", records) is None


def test_detect_congestion_returns_none_with_insufficient_history():
    assert mc._detect_congestion("LANE-CN-LAX", "Shanghai", []) is None
    assert mc._detect_congestion("LANE-CN-LAX", "Shanghai", [_port_record(10)]) is None


def test_detect_congestion_returns_none_when_portcalls_missing_or_invalid():
    records = [{"date": "2026-08-01"}, *[_port_record(20) for _ in range(13)]]

    assert mc._detect_congestion("LANE-CN-LAX", "Shanghai", records) is None


@pytest.mark.asyncio
async def test_fetch_port_activity_returns_attributes_list():
    response = MagicMock()
    response.raise_for_status = MagicMock()
    response.json.return_value = {
        "features": [
            {"attributes": _port_record(10, "2026-08-01")},
            {"attributes": _port_record(20, "2026-07-31")},
        ]
    }
    client = MagicMock()
    client.get = AsyncMock(return_value=response)

    records = await mc.fetch_port_activity("Shanghai", client)

    assert records == [_port_record(10, "2026-08-01"), _port_record(20, "2026-07-31")]


@pytest.mark.asyncio
async def test_fetch_port_activity_returns_empty_list_on_request_failure():
    client = MagicMock()
    client.get = AsyncMock(side_effect=RuntimeError("network down"))

    records = await mc.fetch_port_activity("Shanghai", client)

    assert records == []
