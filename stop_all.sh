#!/bin/bash
# Stop all drone search system services.
set -e

echo "Stopping drone search services..."

# Kill Python services
pkill -f "agents.drone_alpha.main" 2>/dev/null || true
pkill -f "agents.drone_bravo.main" 2>/dev/null || true
pkill -f "agents.drone_charlie.main" 2>/dev/null || true
pkill -f "services.planner.main" 2>/dev/null || true
pkill -f "services.gateway.main" 2>/dev/null || true

# Kill PX4 SITL instances
pkill -f "px4" 2>/dev/null || true

# Kill Gazebo
pkill -f "gz sim" 2>/dev/null || true

# Kill ROS bridge
pkill -f "ros_gz_bridge" 2>/dev/null || true

echo "All services stopped."
