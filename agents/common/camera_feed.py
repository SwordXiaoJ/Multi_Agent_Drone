"""
ROS2 Camera Feed Subscriber.

Subscribes to Gazebo camera topics via ros_gz_bridge.
Runs ROS2 node in a background thread to avoid blocking async agent.
"""

import logging
import threading
import time
from typing import Optional

import numpy as np

logger = logging.getLogger(__name__)


class CameraFeed:
    """
    ROS2-based camera feed subscriber.

    Subscribes to a ROS2 image topic bridged from Gazebo and provides
    the latest frame as a numpy array.

    Usage:
        camera = CameraFeed("drone-alpha", "/drone_alpha/camera/image_raw")
        camera.start()
        frame = camera.get_latest_frame()  # numpy BGR array
        camera.stop()
    """

    def __init__(self, drone_id: str, topic: str):
        self.drone_id = drone_id
        self.topic = topic
        self._latest_frame: Optional[np.ndarray] = None
        self._lock = threading.Lock()
        self._running = False
        self._thread: Optional[threading.Thread] = None
        self._node = None

    def start(self):
        """Start the camera feed in a background thread."""
        if self._running:
            return

        self._running = True
        self._thread = threading.Thread(target=self._ros_spin, daemon=True)
        self._thread.start()
        logger.info(f"[{self.drone_id}] Camera feed started on topic: {self.topic}")

    def stop(self):
        """Stop the camera feed."""
        self._running = False
        if self._thread:
            self._thread.join(timeout=5.0)
        if self._node:
            self._node.destroy_node()
        logger.info(f"[{self.drone_id}] Camera feed stopped")

    def get_latest_frame(self) -> Optional[np.ndarray]:
        """Get the most recent camera frame (thread-safe)."""
        with self._lock:
            return self._latest_frame.copy() if self._latest_frame is not None else None

    def _ros_spin(self):
        """ROS2 spin loop running in background thread."""
        try:
            import rclpy
            from rclpy.node import Node
            from sensor_msgs.msg import Image
            from cv_bridge import CvBridge

            if not rclpy.ok():
                rclpy.init()

            class _CameraNode(Node):
                def __init__(node_self):
                    super().__init__(f"camera_{self.drone_id.replace('-', '_')}")
                    node_self.bridge = CvBridge()
                    node_self.subscription = node_self.create_subscription(
                        Image, self.topic, node_self.image_callback, 10
                    )

                def image_callback(node_self, msg):
                    try:
                        cv_image = node_self.bridge.imgmsg_to_cv2(msg, desired_encoding="bgr8")
                        with self._lock:
                            self._latest_frame = cv_image
                    except Exception as e:
                        logger.error(f"[{self.drone_id}] Image conversion error: {e}")

            self._node = _CameraNode()

            while self._running:
                rclpy.spin_once(self._node, timeout_sec=0.1)

        except ImportError:
            logger.warning(
                f"[{self.drone_id}] ROS2 not available. "
                "Camera feed will use simulated frames. "
                "Install ros-humble-desktop for real camera feed."
            )
            self._simulate_frames()
        except Exception as e:
            logger.error(f"[{self.drone_id}] Camera feed error: {e}")

    def _simulate_frames(self):
        """Generate simulated frames when ROS2 is not available."""
        while self._running:
            # Generate a random 640x480 frame for testing
            frame = np.random.randint(0, 255, (480, 640, 3), dtype=np.uint8)
            with self._lock:
                self._latest_frame = frame
            time.sleep(0.1)  # ~10 FPS

    @property
    def is_running(self) -> bool:
        return self._running

    @property
    def has_frame(self) -> bool:
        with self._lock:
            return self._latest_frame is not None
