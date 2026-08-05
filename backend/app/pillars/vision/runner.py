"""Background task loop for the vision pillar: cycles through the sample
clips (looping each as a simulated live feed), runs YOLOv8n on a frame every
`vision_frame_interval_seconds`, and emits a `RiskEvent` whenever a clip's
rolling anomaly state fires.
"""

from __future__ import annotations

import asyncio
import logging

from app.config import get_settings
from app.core.event_bus import event_bus
from app.core.event_schema import RiskEventCreate
from app.core.pillar_status import pillar_status_tracker
from app.pillars.vision.anomaly_rules import ZoneState, evaluate_frame
from app.pillars.vision.detector import VideoLoopDetector, YoloDetector

logger = logging.getLogger("signalone.vision.runner")

# Maps each sample clip to the demo facility it simulates monitoring.
CLIP_FACILITY_MAP = {
    "worker-zone-detection.mp4": ("FAC-LAX", "Los Angeles Distribution Center"),
    "person-bicycle-car-detection.mp4": ("FAC-DAL", "Dallas Assembly Plant"),
    "people-detection.mp4": ("FAC-ATL", "Atlanta Regional DC"),
}


async def run_vision_pillar_forever() -> None:
    settings = get_settings()
    video_dir = settings.sample_video_dir

    available_clips = [name for name in CLIP_FACILITY_MAP if (video_dir / name).exists()]
    if not available_clips:
        pillar_status_tracker.set("vision", "offline", f"no facility camera feeds found in {video_dir}")
        logger.warning("vision pillar disabled: no sample clips found in %s", video_dir)
        return

    pillar_status_tracker.set("vision", "processing", "starting facility monitoring")
    try:
        detector = await asyncio.to_thread(YoloDetector)
    except Exception:
        logger.exception("failed to load YOLOv8n model - vision pillar disabled")
        pillar_status_tracker.set("vision", "offline", "facility monitoring failed to start")
        return

    loops: dict[str, VideoLoopDetector] = {}
    states: dict[str, ZoneState] = {}
    for clip_name in available_clips:
        loops[clip_name] = VideoLoopDetector(video_dir / clip_name)
        states[clip_name] = ZoneState()

    pillar_status_tracker.set("vision", "online", f"monitoring {len(available_clips)} facilities")

    clip_cycle = list(available_clips)
    idx = 0
    while True:
        try:
            clip_name = clip_cycle[idx % len(clip_cycle)]
            idx += 1
            _, facility_name = CLIP_FACILITY_MAP[clip_name]
            pillar_status_tracker.set("vision", "processing", f"scanning {facility_name}")

            frame = loops[clip_name].read_frame()
            if frame is not None:
                detections = await asyncio.to_thread(detector.detect, frame)
                anomaly = evaluate_frame(detections, states[clip_name])
                if anomaly:
                    facility_id, facility_name = CLIP_FACILITY_MAP[clip_name]
                    event = RiskEventCreate(
                        source_pillar="vision",
                        entity_type="facility",
                        entity_id=facility_id,
                        entity_name=facility_name,
                        severity=anomaly.severity,
                        title=anomaly.title,
                        description=anomaly.description,
                        confidence=anomaly.confidence,
                        raw_payload={**anomaly.raw_payload, "clip": clip_name},
                    )
                    await event_bus.publish(event)
                    logger.info("published vision risk event: %s", event.title)

            pillar_status_tracker.set("vision", "online", f"last scanned {facility_name}")
        except Exception:
            logger.exception("vision pillar loop iteration failed")
            pillar_status_tracker.set("vision", "online", "last scan interrupted, retrying")

        await asyncio.sleep(settings.vision_frame_interval_seconds)
