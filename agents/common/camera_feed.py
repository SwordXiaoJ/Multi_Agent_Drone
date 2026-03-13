"""
Camera Feed Provider.

Provides camera frames to the drone agent for YOLO detection.

Subscribes to ZeroMQ streams published by image_relay.py.
Optimized for low latency (~17ms vs 50ms for file-based relay).
"""

import logging
import threading
import time
from typing import Optional

import cv2
import numpy as np
import zmq

logger = logging.getLogger(__name__)

# Map drone IDs to ZeroMQ ports (must match image_relay.py)
DRONE_PORT_MAP = {
    "drone-alpha-search-001": 5555,
    "drone-bravo-search-001": 5556,
    "drone-charlie-search-001": 5557,
}


class CameraFeed:
    """
    Camera feed provider that subscribes to ZeroMQ image streams.

    Receives frames published by image_relay.py via ZeroMQ.
    Optimized for low latency with no disk I/O.

    Usage:
        camera = CameraFeed("drone-alpha-search-001", "/drone_alpha/camera/image_raw")
        camera.start()
        frame = camera.get_latest_frame()  # numpy BGR array or None
        camera.stop()
    """

    # If no new frame received for this many seconds, consider feed stale
    STALE_THRESHOLD_S = 3.0

    def __init__(self, drone_id: str, topic: str):
        self.drone_id = drone_id
        self.topic = topic  # Not used for ZMQ, but kept for compatibility
        self._latest_frame: Optional[np.ndarray] = None
        self._lock = threading.Lock()
        self._running = False
        self._thread: Optional[threading.Thread] = None
        self._last_frame_time: float = 0.0
        self._frame_count = 0

        # Determine ZeroMQ port
        self._port = DRONE_PORT_MAP.get(drone_id)
        if not self._port:
            # Fallback: try to derive from topic
            if "alpha" in topic:
                self._port = 5555
            elif "bravo" in topic:
                self._port = 5556
            elif "charlie" in topic:
                self._port = 5557
            else:
                raise ValueError(f"Unknown drone_id: {drone_id}, cannot map to ZMQ port")

        # Create ZeroMQ subscriber
        self.zmq_context = zmq.Context()
        self.socket = self.zmq_context.socket(zmq.SUB)
        self.socket.connect(f"tcp://127.0.0.1:{self._port}")
        self.socket.setsockopt(zmq.SUBSCRIBE, b"")  # Subscribe to all messages
        self.socket.setsockopt(zmq.RCVTIMEO, 1000)  # 1 second timeout

    def start(self):
        """Start receiving camera frames in a background thread."""
        if self._running:
            return

        self._running = True
        self._thread = threading.Thread(target=self._receive_loop, daemon=True)
        self._thread.start()
        logger.info(
            f"[{self.drone_id}] Camera feed started, "
            f"subscribing to ZMQ port {self._port}"
        )

    def stop(self):
        """Stop the camera feed."""
        self._running = False
        if self._thread:
            self._thread.join(timeout=5.0)

        # Cleanup ZeroMQ
        self.socket.close()
        self.zmq_context.term()

        logger.info(f"[{self.drone_id}] Camera feed stopped")

    def _receive_loop(self):
        """Receive frames from ZeroMQ in a loop."""
        wait_logged = False

        while self._running:
            try:
                # Receive JPEG-encoded frame (non-blocking with timeout)
                jpg_bytes = self.socket.recv()

                # Decode JPEG to numpy array
                buf = np.frombuffer(jpg_bytes, dtype=np.uint8)
                frame = cv2.imdecode(buf, cv2.IMREAD_COLOR)

                if frame is not None:
                    with self._lock:
                        self._latest_frame = frame
                        self._last_frame_time = time.time()
                        self._frame_count += 1

                    # Log first frame and every 100 frames
                    if self._frame_count == 1:
                        logger.info(
                            f"[{self.drone_id}] Receiving camera frames "
                            f"from ZMQ port {self._port}"
                        )
                        wait_logged = True
                    elif self._frame_count % 100 == 0:
                        logger.info(
                            f"[{self.drone_id}] Frame #{self._frame_count} received "
                            f"({frame.shape[1]}x{frame.shape[0]})"
                        )

            except zmq.Again:
                # Timeout - no frame received
                if not wait_logged:
                    logger.warning(
                        f"[{self.drone_id}] Waiting for frames on ZMQ port {self._port}. "
                        f"Is image_relay.py running?"
                    )
                    wait_logged = True
                time.sleep(0.1)

            except Exception as e:
                logger.error(f"[{self.drone_id}] Frame receive error: {e}")
                time.sleep(0.5)

    def get_latest_frame(self) -> Optional[np.ndarray]:
        """Get the most recent camera frame (thread-safe)."""
        with self._lock:
            return self._latest_frame.copy() if self._latest_frame is not None else None

    @property
    def is_running(self) -> bool:
        return self._running

    @property
    def has_frame(self) -> bool:
        with self._lock:
            return self._latest_frame is not None

    @property
    def frame_is_fresh(self) -> bool:
        """True if the latest frame was received recently (relay is live)."""
        with self._lock:
            if self._last_frame_time == 0:
                return False
            return (time.time() - self._last_frame_time) < self.STALE_THRESHOLD_S
