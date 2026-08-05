"""YOLOv8n (pretrained, no custom training) inference over sample video clips,
looped to simulate a live camera feed. Kept deliberately simple: one detector
class that yields detections for consecutive frames of a clip.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from pathlib import Path

import cv2
from ultralytics import YOLO

logger = logging.getLogger("signalone.vision.detector")

# Classes relevant to a facility/perimeter monitoring demo (COCO class names).
RELEVANT_CLASSES = {"person", "car", "truck", "bicycle", "bus", "motorcycle"}


@dataclass(frozen=True)
class Detection:
    class_name: str
    confidence: float
    box_xyxy: tuple[float, float, float, float]


class VideoLoopDetector:
    """Wraps one video file, looping back to frame 0 at end-of-clip, so it
    behaves like an endless live feed for the demo."""

    def __init__(self, video_path: Path) -> None:
        self.video_path = video_path
        self._cap = cv2.VideoCapture(str(video_path))
        if not self._cap.isOpened():
            raise RuntimeError(f"could not open video clip: {video_path}")

    def read_frame(self):
        ok, frame = self._cap.read()
        if not ok:
            self._cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
            ok, frame = self._cap.read()
        return frame if ok else None

    def release(self) -> None:
        self._cap.release()


class YoloDetector:
    """Thin wrapper over a shared YOLOv8n model instance (loading weights is
    expensive; every clip shares one loaded model)."""

    def __init__(self, model_name: str = "yolov8n.pt", confidence_threshold: float = 0.4) -> None:
        logger.info("loading YOLOv8n weights (%s) - first run may download them", model_name)
        self._model = YOLO(model_name)
        self.confidence_threshold = confidence_threshold

    def detect(self, frame) -> list[Detection]:
        # ultralytics' stubs type predict()'s return ambiguously (Results | Tensor);
        # at runtime with a single image input it's always a list[Results].
        results = self._model.predict(frame, verbose=False, conf=self.confidence_threshold)
        detections: list[Detection] = []
        for result in results:
            names = result.names  # type: ignore[union-attr]
            for box in result.boxes:  # type: ignore[union-attr]
                class_name = names[int(box.cls[0])]
                if class_name not in RELEVANT_CLASSES:
                    continue
                xyxy = tuple(float(v) for v in box.xyxy[0].tolist())
                detections.append(
                    Detection(
                        class_name=class_name,
                        confidence=float(box.conf[0]),
                        box_xyxy=xyxy,  # type: ignore[arg-type]
                    )
                )
        return detections
