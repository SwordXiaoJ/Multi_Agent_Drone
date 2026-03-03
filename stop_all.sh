#!/bin/bash
# Stop all Multi-Drone related processes
# Usage: ./stop_all.sh          (stop services only)
#        ./stop_all.sh --all    (also stop PX4 + Gazebo)

echo "Stopping all Multi-Drone services..."

# Stop from PID file
if [ -f /tmp/drone_services.pids ]; then
    PIDS=$(cat /tmp/drone_services.pids)
    kill $PIDS 2>/dev/null
    rm -f /tmp/drone_services.pids
    echo "  Stopped services from PID file"
fi

# Fallback: kill by process name
pkill -f "image_relay.py" 2>/dev/null && echo "  Stopped image_relay" || true
pkill -f "python3 -m agents.drone" 2>/dev/null && echo "  Stopped drone agents" || true
pkill -f "python3 -m services.planner" 2>/dev/null && echo "  Stopped planner" || true
pkill -f "python3 -m services.gateway" 2>/dev/null && echo "  Stopped gateway" || true
pkill -f "ros_gz_bridge" 2>/dev/null && echo "  Stopped ros_gz_bridge" || true

# PX4 + Gazebo (optional, only with --all flag)
if [ "$1" = "--all" ]; then
    pkill -x px4 2>/dev/null && echo "  Stopped PX4" || true
    pkill -f "gz sim" 2>/dev/null && echo "  Stopped Gazebo (SIGTERM)" || true
    pkill -f "mavsdk_server" 2>/dev/null && echo "  Stopped MAVSDK servers" || true

    # gz sim often ignores SIGTERM, force kill after 3 seconds
    sleep 3
    if pgrep -f "gz sim" > /dev/null 2>&1; then
        pkill -9 -f "gz sim" 2>/dev/null && echo "  Force killed remaining Gazebo processes" || true
    fi

    echo "All processes stopped (including PX4 + Gazebo)."
else
    echo "Services stopped. PX4/Gazebo still running."
    echo "  Use './stop_all.sh --all' to also stop PX4 + Gazebo."
fi
