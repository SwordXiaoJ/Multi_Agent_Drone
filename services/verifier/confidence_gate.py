"""Detection confidence gate."""

import logging
from typing import List

logger = logging.getLogger(__name__)


def check_confidence(detections: List[dict], threshold: float = 0.5) -> bool:
    """Check if any detection meets confidence threshold."""
    for det in detections:
        if det.get("confidence", 0) >= threshold:
            return True
    return False
