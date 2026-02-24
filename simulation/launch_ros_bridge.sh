#!/bin/bash
# Bridge Gazebo camera topics to ROS2.
#
# Prerequisites:
#   - ROS2 Humble: sudo apt install ros-humble-desktop
#   - ros_gz_bridge: sudo apt install ros-humble-ros-gz-bridge ros-humble-ros-gz-image
#
# Usage:
#   source /opt/ros/humble/setup.bash
#   ./launch_ros_bridge.sh

set -e

echo "============================================"
echo "Launching ROS2-Gazebo Camera Bridge"
echo "============================================"

# Source ROS2
if [ -f "/opt/ros/humble/setup.bash" ]; then
    source /opt/ros/humble/setup.bash
else
    echo "ERROR: ROS2 Humble not found at /opt/ros/humble/setup.bash"
    echo "Install: sudo apt install ros-humble-desktop"
    exit 1
fi

echo "Bridging Gazebo camera topics to ROS2..."
echo "  /world/multi_drone_search/model/x500_depth_0/link/camera_link/sensor/camera/image"
echo "  → /drone_alpha/camera/image_raw"
echo ""
echo "Press Ctrl+C to stop."

# Bridge camera topics for all 3 drones
# The exact Gazebo topic names depend on the model/world setup.
# Adjust these if the PX4 model uses different topic names.
ros2 run ros_gz_bridge parameter_bridge \
    "/world/multi_drone_search/model/x500_depth_0/link/camera_link/sensor/camera/image@sensor_msgs/msg/Image@gz.msgs.Image" \
    "/world/multi_drone_search/model/x500_depth_1/link/camera_link/sensor/camera/image@sensor_msgs/msg/Image@gz.msgs.Image" \
    "/world/multi_drone_search/model/x500_depth_2/link/camera_link/sensor/camera/image@sensor_msgs/msg/Image@gz.msgs.Image" \
    --ros-args \
    -r "/world/multi_drone_search/model/x500_depth_0/link/camera_link/sensor/camera/image:=/drone_alpha/camera/image_raw" \
    -r "/world/multi_drone_search/model/x500_depth_1/link/camera_link/sensor/camera/image:=/drone_bravo/camera/image_raw" \
    -r "/world/multi_drone_search/model/x500_depth_2/link/camera_link/sensor/camera/image:=/drone_charlie/camera/image_raw"
