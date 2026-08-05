from __future__ import annotations

import time

from app.pillars.vision.anomaly_rules import LINGER_SECONDS_THRESHOLD, ZoneState, evaluate_frame
from app.pillars.vision.detector import Detection

PERSON = Detection(class_name="person", confidence=0.9, box_xyxy=(0, 0, 10, 10))


def test_no_anomaly_before_threshold_elapses():
    state = ZoneState(occupied_since=time.time())
    assert evaluate_frame([PERSON], state) is None


def test_fires_info_once_when_crossing_threshold():
    state = ZoneState(occupied_since=time.time() - LINGER_SECONDS_THRESHOLD - 1)
    result = evaluate_frame([PERSON], state)
    assert result is not None
    assert result.severity == "info"

    # Same continuous episode, still past the info threshold but not 2x yet:
    # must not re-fire.
    assert evaluate_frame([PERSON], state) is None


def test_fires_warning_once_when_crossing_2x_threshold_then_stops():
    state = ZoneState(occupied_since=time.time() - (LINGER_SECONDS_THRESHOLD * 2) - 1)
    first = evaluate_frame([PERSON], state)
    assert first is not None
    assert first.severity == "warning"

    # Regression guard: on a looping demo clip where the zone is *always*
    # occupied, this must not keep re-firing with an ever-growing dwell time.
    for _ in range(5):
        assert evaluate_frame([PERSON], state) is None


def test_episode_resets_and_can_fire_again_after_zone_clears():
    state = ZoneState(occupied_since=time.time() - (LINGER_SECONDS_THRESHOLD * 2) - 1)
    assert evaluate_frame([PERSON], state) is not None  # first episode's warning

    # Zone clears (no relevant objects detected).
    assert evaluate_frame([], state) is None
    assert state.occupied_since is None

    # A fresh episode starts and can fire its own info-tier event.
    state.occupied_since = time.time() - LINGER_SECONDS_THRESHOLD - 1
    result = evaluate_frame([PERSON], state)
    assert result is not None
    assert result.severity == "info"
