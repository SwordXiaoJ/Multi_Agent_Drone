#!/usr/bin/env python3
"""
Image Relay: bridges ROS2 camera topics to shared files.

Subscribes to ROS2 image topics and saves latest frames as files in /tmp.
This allows the drone agents (running in Python 3.12 venv) to access
camera frames without depending on rclpy directly.

Usage:
    source /opt/ros/humble/setup.bash
    source .venv_ros/bin/activate
    python3 simulation/image_relay.py
"""

import os
import sys
import tempfile

import cv2
import numpy as np
import rclpy
from cv_bridge import CvBridge
from rclpy.node import Node
from sensor_msgs.msg import Image

# Map ROS2 topics to output file paths
TOPIC_FILE_MAP = {
    "/drone_alpha/camera/image_raw": "/tmp/drone_alpha_frame.jpg",
    "/drone_bravo/camera/image_raw": "/tmp/drone_bravo_frame.jpg",
    "/drone_charlie/camera/image_raw": "/tmp/drone_charlie_frame.jpg",
}

# Downscale resolution for YOLO inference performance
TARGET_WIDTH = 640
TARGET_HEIGHT = 480


class ImageRelay(Node):
    def __init__(self):
        super().__init__("image_relay")
        self.bridge = CvBridge()
        self._frame_count = {path: 0 for path in TOPIC_FILE_MAP.values()}

        for topic, path in TOPIC_FILE_MAP.items():
            self.create_subscription(
                Image, topic, lambda msg, p=path: self._callback(msg, p), 10
            )
            self.get_logger().info(f"Subscribed: {topic} -> {path}")

    def _callback(self, msg, output_path):
        try:
            frame = self.bridge.imgmsg_to_cv2(msg, "bgr8")

            # Downscale if needed
            h, w = frame.shape[:2]
            if w != TARGET_WIDTH or h != TARGET_HEIGHT:
                frame = cv2.resize(frame, (TARGET_WIDTH, TARGET_HEIGHT))

            # Atomic write: encode in memory, write bytes to temp file,
            # then rename.  Using imencode avoids the ".tmp" extension
            # issue (cv2.imwrite requires a recognised image extension).
            success, buf = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, 85])
            if not success:
                return
            tmp_path = output_path + ".tmp"
            with open(tmp_path, "wb") as f:
                f.write(buf.tobytes())
            os.rename(tmp_path, output_path)

            self._frame_count[output_path] += 1
            if self._frame_count[output_path] % 100 == 1:
                self.get_logger().info(
                    f"Frame #{self._frame_count[output_path]} saved to {output_path}"
                )

        except Exception as e:
            self.get_logger().error(f"Relay error: {e}")


def main():
    rclpy.init()
    node = ImageRelay()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.shutdown()
        # Cleanup temp files
        for path in TOPIC_FILE_MAP.values():
            try:
                os.remove(path)
            except FileNotFoundError:
                pass


if __name__ == "__main__":
    main()
