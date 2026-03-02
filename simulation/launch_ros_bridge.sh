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
echo "  /world/multi_drone_search/model/x500_depth_0/link/camera_link/sensor/IMX214/image"
echo "  → /drone_alpha/camera/image_raw"
echo ""
echo "Press Ctrl+C to stop."

# Bridge RGB camera (IMX214) topics for all 3 drones.
# Sensor name comes from OakD-Lite model.sdf.
# Using ros-humble-ros-gzharmonic-bridge for Gazebo Harmonic compatibility.
ros2 run ros_gz_bridge parameter_bridge \
    "/world/multi_drone_search/model/x500_depth_0/link/camera_link/sensor/IMX214/image@sensor_msgs/msg/Image@gz.msgs.Image" \
    "/world/multi_drone_search/model/x500_depth_1/link/camera_link/sensor/IMX214/image@sensor_msgs/msg/Image@gz.msgs.Image" \
    "/world/multi_drone_search/model/x500_depth_2/link/camera_link/sensor/IMX214/image@sensor_msgs/msg/Image@gz.msgs.Image" \
    --ros-args \
    -r "/world/multi_drone_search/model/x500_depth_0/link/camera_link/sensor/IMX214/image:=/drone_alpha/camera/image_raw" \
    -r "/world/multi_drone_search/model/x500_depth_1/link/camera_link/sensor/IMX214/image:=/drone_bravo/camera/image_raw" \
    -r "/world/multi_drone_search/model/x500_depth_2/link/camera_link/sensor/IMX214/image:=/drone_charlie/camera/image_raw"
