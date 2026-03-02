#!/bin/bash
# Launch 3 PX4 SITL instances for multi-drone simulation.
#
# Prerequisites:
#   - PX4-Autopilot built: cd ~/PX4-Autopilot && make px4_sitl gz_x500
#   - Gazebo Harmonic installed: sudo apt install gz-harmonic
#
# Usage:
#   ./launch_px4_sitl.sh
#
# This will start:
#   Instance 0 (Alpha): MAVLink UDP 14540, MAVSDK gRPC 50051
#   Instance 1 (Bravo): MAVLink UDP 14541, MAVSDK gRPC 50052
#   Instance 2 (Charlie): MAVLink UDP 14542, MAVSDK gRPC 50053

set -e

PX4_DIR="${PX4_AUTOPILOT_PATH:-$HOME/PX4-Autopilot}"
WORLD_DIR="$(cd "$(dirname "$0")/worlds" && pwd)"
NUM_DRONES=3
MODEL="x500_depth"

if [ ! -d "$PX4_DIR" ]; then
    echo "ERROR: PX4-Autopilot not found at $PX4_DIR"
    echo "Set PX4_AUTOPILOT_PATH or clone: git clone https://github.com/PX4/PX4-Autopilot.git --recursive"
    exit 1
fi

# Copy our custom world to PX4's world directory
if [ -f "$WORLD_DIR/multi_drone_search.sdf" ]; then
    cp "$WORLD_DIR/multi_drone_search.sdf" "$PX4_DIR/Tools/simulation/gz/worlds/" 2>/dev/null || true
    echo "Copied custom world to PX4 worlds directory"
fi

echo "============================================"
echo "Launching $NUM_DRONES PX4 SITL instances"
echo "PX4 Directory: $PX4_DIR"
echo "Model: $MODEL"
echo "============================================"

cd "$PX4_DIR"

# Use PX4's multi-vehicle launch script
if [ -f "Tools/simulation/gz/sitl_multiple_run.sh" ]; then
    echo "Using PX4 multi-vehicle launch script..."
    PX4_GZ_WORLD=multi_drone_search \
        bash Tools/simulation/gz/sitl_multiple_run.sh -n $NUM_DRONES -m $MODEL
else
    echo "Multi-vehicle script not found. Launching instances manually..."

    # Instance 0 (Alpha)
    echo "Starting PX4 instance 0 (Drone Alpha)..."
    PX4_SYS_AUTOSTART=4001 \
    PX4_SIM_MODEL=gz_${MODEL} \
    PX4_GZ_MODEL_POSE="0,0,0,0,0,0" \
    PX4_GZ_WORLD=multi_drone_search \
        ./build/px4_sitl_default/bin/px4 -i 0 &

    sleep 5

    # Instance 1 (Bravo)
    echo "Starting PX4 instance 1 (Drone Bravo)..."
    PX4_SYS_AUTOSTART=4001 \
    PX4_SIM_MODEL=gz_${MODEL} \
    PX4_GZ_MODEL_POSE="0,10,0,0,0,0" \
    PX4_GZ_WORLD=multi_drone_search \
        ./build/px4_sitl_default/bin/px4 -i 1 &

    sleep 5

    # Instance 2 (Charlie)
    echo "Starting PX4 instance 2 (Drone Charlie)..."
    PX4_SYS_AUTOSTART=4001 \
    PX4_SIM_MODEL=gz_${MODEL} \
    PX4_GZ_MODEL_POSE="0,20,0,0,0,0" \
    PX4_GZ_WORLD=multi_drone_search \
        ./build/px4_sitl_default/bin/px4 -i 2 &

    echo "All instances launched. Waiting..."
    wait
fi
