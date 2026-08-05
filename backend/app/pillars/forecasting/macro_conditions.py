"""Real national-level context for Delay Forecasting's "why" - not a new
pillar. Two real, free, no-API-key sources feed the same cache:

- NOAA/National Weather Service active alerts (US-only) for each demo
  lane's *destination* facility - the only side NWS can cover.
- IMF PortWatch daily port-call counts for each lane's *origin* seaport,
  where one exists - `LANE-MX-DAL` has no real seaport at its origin
  (Monterrey is inland), so it only ever gets a weather signal.

Both are cached as the same `MacroSignal` shape so `forecasting/runner.py`
can cite whichever is present for a lane without caring which source
produced it.

Deliberately does not touch `pillar_status_tracker`: it shares the
"forecasting" pillar slot with the main forecasting loop, and a second,
independently-timed loop writing to the same status would race against it
for no real benefit - this module's health is observable via logs.
"""

from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass

import httpx

from app.config import get_settings

logger = logging.getLogger("supplyguard.forecasting.macro_conditions")

# Lane -> (lat, lon) of that lane's *destination* facility (see
# app/seed/demo_entities.py LANES/SKUS). NWS only covers the US, so only the
# destination side of each lane is coverable - Dallas, Los Angeles, Atlanta.
LANE_NOAA_POINTS: dict[str, tuple[float, float]] = {
    "LANE-MX-DAL": (32.7767, -96.7970),  # Dallas Assembly Plant
    "LANE-CN-LAX": (34.0549, -118.2426),  # Los Angeles Distribution Center
    "LANE-VN-ATL": (33.7490, -84.3880),  # Atlanta Regional DC
}

_USER_AGENT = "SupplyGuard/1.0 (supply-chain risk demo; contact@supplyguard.io)"

# Lane -> PortWatch `portname` for that lane's *origin* seaport. Deliberately
# excludes LANE-MX-DAL: Monterrey is an inland manufacturing city, not a
# seaport, so a port-activity dataset cannot and should not apply to it.
LANE_PORTWATCH_PORTS: dict[str, str] = {
    "LANE-CN-LAX": "Shanghai",
    "LANE-VN-ATL": "Cat Lai (Saigon New Port)",
}

# A day's vessel-call count deviating this much from the trailing average
# is reported as "unusual port activity" - a proxy signal, not a precise
# congestion measurement (PortWatch has no congestion index field).
_PORT_ANOMALY_THRESHOLD = 0.4


@dataclass(frozen=True)
class MacroSignal:
    lane_id: str
    event_type: str
    headline: str
    severity: str
    effective_at: str


_latest_signal: dict[str, MacroSignal] = {}


def get_latest_signal(lane_id: str) -> MacroSignal | None:
    return _latest_signal.get(lane_id)


def _parse_feature(lane_id: str, feature: dict) -> MacroSignal | None:
    props = feature.get("properties")
    if not isinstance(props, dict):
        return None
    event_type = props.get("event")
    headline = props.get("headline")
    if not event_type or not headline:
        return None
    return MacroSignal(
        lane_id=lane_id,
        event_type=event_type,
        headline=headline,
        severity=props.get("severity", "Unknown"),
        effective_at=props.get("effective", ""),
    )


async def fetch_active_alerts(lat: float, lon: float, client: httpx.AsyncClient) -> list[dict]:
    """Returns the raw GeoJSON `features` list of currently active NWS
    alerts near (lat, lon). Empty list on any request/parse failure -
    callers treat "no signal" and "fetch failed" the same way."""
    try:
        response = await client.get(
            f"{get_settings().noaa_alerts_base_url}/alerts/active",
            params={"point": f"{lat},{lon}"},
            headers={"User-Agent": _USER_AGENT, "Accept": "application/geo+json"},
        )
        response.raise_for_status()
        data = response.json()
    except Exception:
        logger.exception("failed to fetch NWS alerts for point (%s, %s)", lat, lon)
        return []

    features = data.get("features")
    return features if isinstance(features, list) else []


async def fetch_port_activity(port_name: str, client: httpx.AsyncClient) -> list[dict]:
    """Returns the last 14 days of raw `{date, portname, portcalls}` records
    for `port_name`, most recent first. Empty list on any request/parse
    failure - same "no signal" treatment as `fetch_active_alerts`."""
    try:
        response = await client.get(
            f"{get_settings().portwatch_base_url}/query",
            params={
                "where": f"portname='{port_name}'",
                "outFields": "date,portname,portcalls",
                "orderByFields": "date DESC",
                "resultRecordCount": 14,
                "f": "json",
            },
        )
        response.raise_for_status()
        data = response.json()
    except Exception:
        logger.exception("failed to fetch PortWatch activity for %s", port_name)
        return []

    features = data.get("features")
    if not isinstance(features, list):
        return []
    return [f["attributes"] for f in features if isinstance(f, dict) and isinstance(f.get("attributes"), dict)]


def _detect_congestion(lane_id: str, port_name: str, records: list[dict]) -> MacroSignal | None:
    """`records` is most-recent-first. Flags a signal when the latest day's
    `portcalls` deviates from the trailing average (excluding that day) by
    more than `_PORT_ANOMALY_THRESHOLD`. Needs at least one prior day to
    compare against."""
    if len(records) < 2:
        return None

    latest, history = records[0], records[1:]
    latest_calls = latest.get("portcalls")
    history_calls: list[float] = []
    for row in history:
        value = row.get("portcalls")
        if isinstance(value, (int, float)):
            history_calls.append(float(value))
    if not isinstance(latest_calls, (int, float)) or not history_calls:
        return None

    baseline = sum(history_calls) / len(history_calls)
    if baseline <= 0:
        return None

    deviation = (latest_calls - baseline) / baseline
    if abs(deviation) < _PORT_ANOMALY_THRESHOLD:
        return None

    direction = "below" if deviation < 0 else "above"
    return MacroSignal(
        lane_id=lane_id,
        event_type="Port Activity Anomaly",
        headline=(
            f"Vessel calls at {port_name} are {abs(deviation):.0%} {direction} the trailing "
            f"2-week average ({latest_calls:.0f} vs. {baseline:.1f})"
        ),
        severity="Moderate",
        effective_at=str(latest.get("date", "")),
    )


async def refresh_all_lanes(client: httpx.AsyncClient) -> None:
    for lane_id, (lat, lon) in LANE_NOAA_POINTS.items():
        features = await fetch_active_alerts(lat, lon, client)
        signal = _parse_feature(lane_id, features[0]) if features else None
        if signal:
            _latest_signal[lane_id] = signal
        else:
            _latest_signal.pop(lane_id, None)

    # Port signal takes priority over weather for these 2 lanes (it's the
    # origin-side cause, closer to the actual disruption) - but only when
    # one is actually found. Unlike the weather loop above, absence of a
    # port signal must NOT clear whatever weather already set for this lane
    # a moment ago; it just means "no port-side cause this cycle."
    for lane_id, port_name in LANE_PORTWATCH_PORTS.items():
        records = await fetch_port_activity(port_name, client)
        signal = _detect_congestion(lane_id, port_name, records)
        if signal:
            _latest_signal[lane_id] = signal


async def run_macro_conditions_forever() -> None:
    settings = get_settings()
    async with httpx.AsyncClient(timeout=10.0) as client:
        while True:
            try:
                await refresh_all_lanes(client)
                logger.info(
                    "macro conditions refreshed: %s lane(s) with an active signal",
                    len(_latest_signal),
                )
            except Exception:
                logger.exception("macro conditions loop iteration failed")

            await asyncio.sleep(settings.macro_check_interval_seconds)
