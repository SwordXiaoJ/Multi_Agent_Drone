#!/bin/bash
# Complete simulation setup: launch Gazebo + PX4 + ROS bridge.
#
# Usage:
#   ./setup_simulation.sh

set -e

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"

echo "============================================"
echo "Multi-Drone Search Simulation Setup"
echo "============================================"
echo ""

# Step 1: Launch PX4 SITL with Gazebo
echo "[1/2] Launching PX4 SITL instances with Gazebo..."
bash "$SCRIPT_DIR/launch_px4_sitl.sh" &
PX4_PID=$!

# Wait for Gazebo and PX4 to initialize
echo "Waiting 15 seconds for PX4/Gazebo to start..."
sleep 15

# Step 2: Launch ROS2 bridge
echo "[2/2] Launching ROS2-Gazebo camera bridge..."
bash "$SCRIPT_DIR/launch_ros_bridge.sh" &
BRIDGE_PID=$!

echo ""
echo "============================================"
echo "Simulation running!"
echo "  PX4 SITL PID: $PX4_PID"
echo "  ROS Bridge PID: $BRIDGE_PID"
echo ""
echo "Drone instances:"
echo "  Alpha: udp://:14540 (MAVSDK port 50051)"
echo "  Bravo: udp://:14541 (MAVSDK port 50052)"
echo "  Charlie: udp://:14542 (MAVSDK port 50053)"
echo ""
echo "Press Ctrl+C to stop all."
echo "============================================"

# Wait for both processes
trap "kill $PX4_PID $BRIDGE_PID 2>/dev/null; exit" INT TERM
wait
