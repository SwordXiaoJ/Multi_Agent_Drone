#!/usr/bin/env python3
"""
Image Relay: bridges ROS2 camera topics to ZeroMQ streams.

Subscribes to ROS2 image topics and publishes frames via ZeroMQ.
This allows the drone agents (running in Python 3.12 venv) to access
camera frames without depending on rclpy directly.

Optimized for low latency (~17ms vs 50ms for file-based relay).

Usage:
    source /opt/ros/humble/setup.bash
    source .venv_ros/bin/activate
    python3 simulation/image_relay.py
"""

import cv2
import numpy as np
import rclpy
import zmq
from cv_bridge import CvBridge
from rclpy.node import Node
from sensor_msgs.msg import Image

# Map ROS2 topics to ZeroMQ ports
TOPIC_PORT_MAP = {
    "/drone_alpha/camera/image_raw": 5555,
    "/drone_bravo/camera/image_raw": 5556,
    "/drone_charlie/camera/image_raw": 5557,
}

# Downscale resolution for YOLO inference performance
TARGET_WIDTH = 640
TARGET_HEIGHT = 480


class ImageRelay(Node):
    def __init__(self):
        super().__init__("image_relay_zmq")
        self.bridge = CvBridge()
        self._frame_count = {port: 0 for port in TOPIC_PORT_MAP.values()}

        # Create ZeroMQ context and publishers
        self.zmq_context = zmq.Context()
        self._zmq_publishers = {}

        for topic, port in TOPIC_PORT_MAP.items():
            # Create ZeroMQ PUB socket
            socket = self.zmq_context.socket(zmq.PUB)
            socket.bind(f"tcp://127.0.0.1:{port}")
            self._zmq_publishers[topic] = socket

            # Subscribe to ROS2 topic
            self.create_subscription(
                Image, topic, lambda msg, t=topic: self._callback(msg, t), 10
            )
            self.get_logger().info(f"Subscribed: {topic} -> ZMQ port {port}")

    def _callback(self, msg, topic):
        try:
            # Convert ROS Image to OpenCV format
            frame = self.bridge.imgmsg_to_cv2(msg, "bgr8")

            # Downscale if needed
            h, w = frame.shape[:2]
            if w != TARGET_WIDTH or h != TARGET_HEIGHT:
                frame = cv2.resize(frame, (TARGET_WIDTH, TARGET_HEIGHT))

            # Encode frame to JPEG in memory
            success, buf = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, 85])
            if not success:
                return

            # Publish via ZeroMQ (no disk I/O!)
            self._zmq_publishers[topic].send(buf.tobytes(), zmq.NOBLOCK)

            # Log progress
            port = TOPIC_PORT_MAP[topic]
            self._frame_count[port] += 1
            if self._frame_count[port] % 100 == 1:
                self.get_logger().info(
                    f"Frame #{self._frame_count[port]} published to ZMQ port {port}"
                )

        except Exception as e:
            self.get_logger().error(f"Relay error for {topic}: {e}")


def main():
    rclpy.init()
    node = ImageRelay()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        # Cleanup ZeroMQ sockets
        for socket in node._zmq_publishers.values():
            socket.close()
        node.zmq_context.term()
        node.destroy_node()
        rclpy.shutdown()


if __name__ == "__main__":
    main()
