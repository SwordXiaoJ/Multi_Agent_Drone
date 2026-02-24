#!/bin/bash
# Start the Gazebo + PX4 simulation.
set -e
cd "$(dirname "$0")/../simulation"

echo "Starting simulation (Gazebo + PX4 SITL + ROS2 bridge)..."
bash setup_simulation.sh
