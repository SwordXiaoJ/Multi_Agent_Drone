#!/bin/bash
# 停止所有 Multi-Drone 相关进程
# 用法：./stop_all.sh          (只停服务)
#       ./stop_all.sh --all    (连 PX4 + Gazebo 一起停)

echo "Stopping all Multi-Drone services..."

# 从 PID 文件停止
if [ -f /tmp/drone_services.pids ]; then
    PIDS=$(cat /tmp/drone_services.pids)
    kill $PIDS 2>/dev/null
    rm -f /tmp/drone_services.pids
    echo "  Stopped services from PID file"
fi

# 兜底：按进程名杀
pkill -f "image_relay.py" 2>/dev/null && echo "  Stopped image_relay" || true
pkill -f "python3 -m agents.drone" 2>/dev/null && echo "  Stopped drone agents" || true
pkill -f "python3 -m services.planner" 2>/dev/null && echo "  Stopped planner" || true
pkill -f "python3 -m services.gateway" 2>/dev/null && echo "  Stopped gateway" || true
pkill -f "ros_gz_bridge" 2>/dev/null && echo "  Stopped ros_gz_bridge" || true

# PX4 + Gazebo（可选，加 --all 参数才杀）
if [ "$1" = "--all" ]; then
    pkill -x px4 2>/dev/null && echo "  Stopped PX4" || true
    pkill -f "gz sim" 2>/dev/null && echo "  Stopped Gazebo" || true
    echo "All processes stopped (including PX4 + Gazebo)."
else
    echo "Services stopped. PX4/Gazebo still running."
    echo "  Use './stop_all.sh --all' to also stop PX4 + Gazebo."
fi
