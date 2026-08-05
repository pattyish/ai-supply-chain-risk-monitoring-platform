"""Two deliberately simple, explainable rules turn raw YOLO detections into
anomalies:

1. Object-count threshold: too many relevant objects in a single frame
   (crowding / unexpected vehicle cluster).
2. Lingering-in-zone: the zone has had at least one relevant object present
   continuously for longer than a duration threshold (a stall/backlog, not a
   single frame's noise).

No per-object identity tracking - counting "is the zone occupied" over
consecutive frames is enough to be visibly correct on the sample clips and
is easy to explain in a live demo.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field

from app.core.event_schema import Severity
from app.pillars.vision.detector import Detection

OBJECT_COUNT_THRESHOLD = 4
LINGER_SECONDS_THRESHOLD = 12.0


@dataclass
class ZoneState:
    """Per-clip rolling state used to evaluate the lingering rule.

    The lingering rule fires at most once per severity tier per continuous
    occupancy episode (info at the threshold, warning at 2x), rather than on
    a time-based cooldown - on a looping demo clip where the zone is *always*
    occupied, a cooldown alone would re-fire forever with an ever-growing,
    increasingly meaningless dwell time. Episode state resets only when the
    zone actually clears (no relevant object detected in a frame).
    """

    occupied_since: float | None = None
    linger_info_fired: bool = False
    linger_warning_fired: bool = False
    last_anomaly_at: dict[str, float] = field(default_factory=dict)

    def cooldown_ok(self, rule: str, cooldown_seconds: float = 45.0) -> bool:
        last = self.last_anomaly_at.get(rule)
        return last is None or (time.time() - last) >= cooldown_seconds

    def mark_fired(self, rule: str) -> None:
        self.last_anomaly_at[rule] = time.time()

    def reset_occupancy(self) -> None:
        self.occupied_since = None
        self.linger_info_fired = False
        self.linger_warning_fired = False


@dataclass(frozen=True)
class AnomalyResult:
    rule: str
    severity: Severity
    title: str
    description: str
    confidence: float
    raw_payload: dict


def evaluate_frame(detections: list[Detection], state: ZoneState) -> AnomalyResult | None:
    """Returns at most one anomaly per frame (count-threshold takes priority
    since it's the more immediately visible signal)."""
    count = len(detections)
    now = time.time()

    if count >= OBJECT_COUNT_THRESHOLD:
        if not state.occupied_since:
            state.occupied_since = now
        if state.cooldown_ok("object_count_threshold"):
            state.mark_fired("object_count_threshold")
            class_breakdown: dict[str, int] = {}
            for d in detections:
                class_breakdown[d.class_name] = class_breakdown.get(d.class_name, 0) + 1
            avg_conf = sum(d.confidence for d in detections) / count
            return AnomalyResult(
                rule="object_count_threshold",
                severity="warning",
                title=f"Object count threshold exceeded ({count} objects)",
                description=(
                    f"Detected {count} relevant objects in a single frame "
                    f"(threshold: {OBJECT_COUNT_THRESHOLD}): {class_breakdown}."
                ),
                confidence=round(min(0.95, avg_conf), 2),
                raw_payload={"rule": "object_count_threshold", "count": count,
                             "threshold": OBJECT_COUNT_THRESHOLD, "class_breakdown": class_breakdown},
            )
        return None

    if count > 0:
        if state.occupied_since is None:
            state.occupied_since = now
        dwell = now - state.occupied_since
        avg_conf = sum(d.confidence for d in detections) / count

        if dwell >= LINGER_SECONDS_THRESHOLD * 2 and not state.linger_warning_fired:
            # Crossing the warning tier implies the info tier is also covered -
            # mark both so a delayed first evaluation (dwell already past 2x)
            # doesn't later fire a redundant "info" event for the same episode.
            state.linger_warning_fired = True
            state.linger_info_fired = True
            return AnomalyResult(
                rule="lingering_object",
                severity="warning",
                title="Object lingering in zone past threshold",
                description=(
                    f"Zone has been continuously occupied by at least one relevant object for "
                    f"{dwell:.0f}s - well past the {LINGER_SECONDS_THRESHOLD:.0f}s threshold."
                ),
                confidence=round(min(0.9, avg_conf), 2),
                raw_payload={"rule": "lingering_object", "dwell_seconds": round(dwell, 1),
                             "threshold_seconds": LINGER_SECONDS_THRESHOLD},
            )
        if dwell >= LINGER_SECONDS_THRESHOLD and not state.linger_info_fired:
            state.linger_info_fired = True
            return AnomalyResult(
                rule="lingering_object",
                severity="info",
                title="Object lingering in zone past threshold",
                description=(
                    f"Zone has been continuously occupied by at least one relevant object for "
                    f"{dwell:.0f}s (threshold: {LINGER_SECONDS_THRESHOLD:.0f}s)."
                ),
                confidence=round(min(0.9, avg_conf), 2),
                raw_payload={"rule": "lingering_object", "dwell_seconds": round(dwell, 1),
                             "threshold_seconds": LINGER_SECONDS_THRESHOLD},
            )
        return None

    state.reset_occupancy()
    return None
