"""
Camera Feed Provider.

Provides camera frames to the drone agent for YOLO detection.

Supports two modes:
1. File-based relay (default): reads frames from /tmp shared files written
   by image_relay.py (a separate ROS2 Python 3.10 process).
2. Direct ROS2: uses rclpy to subscribe directly (requires Python 3.10 + ROS2).

The file-based relay avoids Python version conflicts (project venv is 3.12,
ROS2 Humble packages are 3.10).
"""

import logging
import os
import threading
import time
from typing import Optional

import cv2
import numpy as np

logger = logging.getLogger(__name__)

# Map drone IDs to relay file paths (written by image_relay.py)
RELAY_FILE_MAP = {
    "drone-alpha-search-001": "/tmp/drone_alpha_frame.jpg",
    "drone-bravo-search-001": "/tmp/drone_bravo_frame.jpg",
    "drone-charlie-search-001": "/tmp/drone_charlie_frame.jpg",
}


class CameraFeed:
    """
    Camera feed provider that reads frames from shared files.

    The image_relay.py process (running in a Python 3.10 + ROS2 environment)
    subscribes to Gazebo camera topics and writes frames to /tmp/*.jpg.
    This class reads those files to provide frames for YOLO detection.

    Usage:
        camera = CameraFeed("drone-alpha-search-001", "/drone_alpha/camera/image_raw")
        camera.start()
        frame = camera.get_latest_frame()  # numpy BGR array or None
        camera.stop()
    """

    def __init__(self, drone_id: str, topic: str):
        self.drone_id = drone_id
        self.topic = topic
        self._latest_frame: Optional[np.ndarray] = None
        self._lock = threading.Lock()
        self._running = False
        self._thread: Optional[threading.Thread] = None

        # Determine relay file path
        self._relay_file = RELAY_FILE_MAP.get(drone_id)
        if not self._relay_file:
            # Fallback: derive from topic name
            # e.g. /drone_alpha/camera/image_raw -> /tmp/drone_alpha_frame.jpg
            parts = topic.strip("/").split("/")
            if len(parts) >= 1:
                self._relay_file = f"/tmp/{parts[0]}_frame.jpg"
            else:
                self._relay_file = f"/tmp/{drone_id.replace('-', '_')}_frame.jpg"

    def start(self):
        """Start reading camera frames in a background thread."""
        if self._running:
            return

        self._running = True
        self._thread = threading.Thread(target=self._read_loop, daemon=True)
        self._thread.start()
        logger.info(
            f"[{self.drone_id}] Camera feed started, "
            f"reading from relay file: {self._relay_file}"
        )

    def stop(self):
        """Stop the camera feed."""
        self._running = False
        if self._thread:
            self._thread.join(timeout=5.0)
        logger.info(f"[{self.drone_id}] Camera feed stopped")

    def get_latest_frame(self) -> Optional[np.ndarray]:
        """Get the most recent camera frame (thread-safe)."""
        with self._lock:
            return self._latest_frame.copy() if self._latest_frame is not None else None

    def _read_loop(self):
        """Read frames from relay file in a loop."""
        wait_logged = False

        while self._running:
            try:
                if os.path.exists(self._relay_file):
                    frame = cv2.imread(self._relay_file)
                    if frame is not None:
                        with self._lock:
                            self._latest_frame = frame
                        if not wait_logged:
                            logger.info(
                                f"[{self.drone_id}] Receiving camera frames "
                                f"from {self._relay_file}"
                            )
                            wait_logged = True
                    time.sleep(0.05)  # ~20 FPS read rate
                else:
                    if not wait_logged:
                        logger.warning(
                            f"[{self.drone_id}] Relay file not found: {self._relay_file}. "
                            f"Is image_relay.py running?"
                        )
                        wait_logged = True
                    time.sleep(1.0)  # Wait for relay to start

            except Exception as e:
                logger.error(f"[{self.drone_id}] Frame read error: {e}")
                time.sleep(0.5)

    @property
    def is_running(self) -> bool:
        return self._running

    @property
    def has_frame(self) -> bool:
        with self._lock:
            return self._latest_frame is not None
