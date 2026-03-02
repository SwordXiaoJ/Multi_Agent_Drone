#!/bin/bash
# 阶段 2：启动 3 架 PX4 SITL 实例
# 关键：必须从 rootfs 目录运行，PX4 init 脚本才能找到 gz_env.sh

set -e

# 确保 DISPLAY 设置正确（Gazebo GUI 需要 X11）
export DISPLAY="${DISPLAY:-:1}"

# 强制 Gazebo 使用 GLX 而非 EGL（解决 NVIDIA 下 EGL dri2 黑屏问题）
export __GLX_VENDOR_LIBRARY_NAME=nvidia
export MESA_LOADER_DRIVER_OVERRIDE=nvidia
export GZ_RENDERING_ENGINE=ogre2

PX4_DIR="/home/jian/multi_drone/PX4-Autopilot"
PX4_BIN="$PX4_DIR/build/px4_sitl_default/bin/px4"
ROOTFS="$PX4_DIR/build/px4_sitl_default/rootfs"

if [ ! -f "$PX4_BIN" ]; then
    echo "ERROR: PX4 binary not found at $PX4_BIN"
    exit 1
fi

# 清理残留进程
pkill -x px4 2>/dev/null || true
pkill -f "gz sim" 2>/dev/null || true
sleep 2

echo "============================================"
echo "Launching 3 PX4 SITL instances (x500_depth)"
echo "============================================"

# 关键：从 rootfs 目录运行，这样 init 脚本能找到 gz_env.sh
cd "$ROOTFS"

# Instance 0 (Alpha) — 启动 Gazebo + GUI + 第一架无人机
# PX4_GZ_WORLD=multi_drone_search 使用自定义世界（含 Sensors 渲染插件 + 目标模型）
echo "[1/3] Starting Alpha (instance 0, port 14540)..."
PX4_SYS_AUTOSTART=4002 \
PX4_SIM_MODEL=gz_x500_depth \
PX4_GZ_WORLD=multi_drone_search \
PX4_GZ_MODEL_POSE="0,100,0,0,0,0" \
    $PX4_BIN -i 0 -d "$PX4_DIR/build/px4_sitl_default/etc" &
PID0=$!

echo "Waiting 20s for Gazebo to fully start..."
sleep 20

# Instance 1 (Bravo) — 不开新 GUI
echo "[2/3] Starting Bravo (instance 1, port 14541)..."
PX4_SYS_AUTOSTART=4002 \
PX4_SIM_MODEL=gz_x500_depth \
PX4_GZ_MODEL_POSE="0,0,0,0,0,0" \
HEADLESS=1 \
    $PX4_BIN -i 1 -d "$PX4_DIR/build/px4_sitl_default/etc" &
PID1=$!

echo "Waiting 10s..."
sleep 10

# Instance 2 (Charlie) — 不开新 GUI
echo "[3/3] Starting Charlie (instance 2, port 14542)..."
PX4_SYS_AUTOSTART=4002 \
PX4_SIM_MODEL=gz_x500_depth \
PX4_GZ_MODEL_POSE="0,-100,0,0,0,0" \
HEADLESS=1 \
    $PX4_BIN -i 2 -d "$PX4_DIR/build/px4_sitl_default/etc" &
PID2=$!

echo ""
echo "============================================"
echo "3 drones launched!"
echo "  Alpha  (PID $PID0): udp://:14540"
echo "  Bravo  (PID $PID1): udp://:14541"
echo "  Charlie(PID $PID2): udp://:14542"
echo ""
echo "Press Ctrl+C to stop all."
echo "============================================"

trap "kill $PID0 $PID1 $PID2 2>/dev/null; pkill -f 'gz sim' 2>/dev/null; exit" INT TERM
wait
