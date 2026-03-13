"""
YOLO Object Detector.

Runs YOLOv8 inference on camera frames to detect objects.
"""

import logging
from typing import List, Tuple, Optional, Set

import numpy as np

logger = logging.getLogger(__name__)

# VisDrone class names that map to search targets
# VisDrone classes: pedestrian, people, bicycle, car, van, truck,
#                   tricycle, awning-tricycle, bus, motor
TARGET_CLASS_MAPPING = {
    "tank": {"truck", "bus", "van"},
    "vehicle": {"car", "van", "truck", "bus", "motor"},
    "person": {"pedestrian", "people"},
    "aircraft": set(),  # Not in VisDrone
    "boat": set(),      # Not in VisDrone
    "any": None,        # Match all classes
}


class YOLODetector:
    """
    YOLO-based object detector for drone camera frames.

    Usage:
        detector = YOLODetector("yolov8n.pt", confidence=0.5)
        detections = detector.detect(frame, target_classes={"car", "truck"})
    """

    def __init__(self, model_path: str = "yolov8l-visdrone.pt", confidence: float = 0.08):
        self.model_path = model_path
        self.confidence = confidence
        self._model = None
        self._load_model()

    def _load_model(self):
        """Load YOLO model."""
        try:
            from ultralytics import YOLO
            self._model = YOLO(self.model_path)
            logger.info(f"YOLO model loaded: {self.model_path}")
        except Exception as e:
            logger.error(f"Failed to load YOLO model: {e}")

    def detect(
        self,
        frame: np.ndarray,
        target_classes: Optional[Set[str]] = None
    ) -> List[Tuple[str, float, List[float]]]:
        """
        Run detection on a single frame.

        Args:
            frame: BGR image as numpy array
            target_classes: Set of COCO class names to filter for.
                          If None, return all detections.

        Returns:
            List of (label, confidence, [x1, y1, x2, y2]) tuples
        """
        if self._model is None:
            return []

        results = self._model(frame, conf=self.confidence, verbose=False)
        detections = []

        for result in results:
            for box in result.boxes:
                label = result.names[int(box.cls[0])]
                conf = float(box.conf[0])
                bbox = box.xyxy[0].tolist()

                if target_classes is None or label in target_classes:
                    detections.append((label, conf, bbox))

        return detections

    @staticmethod
    def resolve_target_classes(target_type: str) -> Optional[Set[str]]:
        """
        Resolve a search target type to COCO class names.

        Args:
            target_type: High-level target like "tank", "vehicle", "person"

        Returns:
            Set of COCO class names, or None for "any"
        """
        return TARGET_CLASS_MAPPING.get(target_type.lower())
