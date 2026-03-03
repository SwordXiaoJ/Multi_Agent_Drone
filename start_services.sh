#!/bin/bash
# Start Image Relay + 5 Agent/Service processes
# Prerequisites: PX4 drones running (launch_3_drones.sh)
#                ROS2 Bridge running (simulation/launch_ros_bridge.sh)
#
# Usage: ./start_services.sh

set -e

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$SCRIPT_DIR"

# Clean old logs
rm -f /tmp/relay.log /tmp/alpha.log /tmp/bravo.log /tmp/charlie.log /tmp/planner.log /tmp/gateway.log

echo "============================================"
echo "Starting Multi-Drone Services"
echo "============================================"

# --- 1. Image Relay (Python 3.10 + ROS2) ---
echo "[1/6] Starting Image Relay..."
bash -c "source .venv_ros/bin/activate && source /opt/ros/humble/setup.bash && python3 simulation/image_relay.py > /tmp/relay.log 2>&1" &
RELAY_PID=$!
sleep 2

# Verify relay started
if kill -0 $RELAY_PID 2>/dev/null; then
    echo "  Image Relay started (PID $RELAY_PID)"
else
    echo "  WARNING: Image Relay failed to start, check /tmp/relay.log"
fi

# --- 2. Agent Services (Python 3.12 venv) ---
echo "[2/6] Starting Drone Alpha..."
bash -c "source .venv/bin/activate && set -a && source .env && set +a && python3 -m agents.drone_alpha.main > /tmp/alpha.log 2>&1" &
ALPHA_PID=$!

echo "[3/6] Starting Drone Bravo..."
bash -c "source .venv/bin/activate && set -a && source .env && set +a && python3 -m agents.drone_bravo.main > /tmp/bravo.log 2>&1" &
BRAVO_PID=$!

echo "[4/6] Starting Drone Charlie..."
bash -c "source .venv/bin/activate && set -a && source .env && set +a && python3 -m agents.drone_charlie.main > /tmp/charlie.log 2>&1" &
CHARLIE_PID=$!

echo "[5/6] Starting Planner..."
bash -c "source .venv/bin/activate && set -a && source .env && set +a && python3 -m services.planner.main > /tmp/planner.log 2>&1" &
PLANNER_PID=$!

echo "[6/6] Starting Gateway..."
bash -c "source .venv/bin/activate && set -a && source .env && set +a && python3 -m services.gateway.main > /tmp/gateway.log 2>&1" &
GATEWAY_PID=$!

sleep 3

echo ""
echo "============================================"
echo "All services started!"
echo "  Image Relay : PID $RELAY_PID   (log: /tmp/relay.log)"
echo "  Drone Alpha : PID $ALPHA_PID   (log: /tmp/alpha.log)"
echo "  Drone Bravo : PID $BRAVO_PID   (log: /tmp/bravo.log)"
echo "  Drone Charlie: PID $CHARLIE_PID (log: /tmp/charlie.log)"
echo "  Planner     : PID $PLANNER_PID (log: /tmp/planner.log)"
echo "  Gateway     : PID $GATEWAY_PID (log: /tmp/gateway.log)"
echo ""
echo "Test: curl -s -X POST http://localhost:8080/v1/search \\"
echo "  -H 'Content-Type: application/json' \\"
echo "  -d '{\"prompt\": \"search for vehicles in zone A\"}'"
echo ""
echo "Press Ctrl+C to stop all services."
echo "============================================"

# Save PIDs for stop script
echo "$RELAY_PID $ALPHA_PID $BRAVO_PID $CHARLIE_PID $PLANNER_PID $GATEWAY_PID" > /tmp/drone_services.pids

trap "kill $RELAY_PID $ALPHA_PID $BRAVO_PID $CHARLIE_PID $PLANNER_PID $GATEWAY_PID 2>/dev/null; rm -f /tmp/drone_services.pids; echo 'All services stopped.'; exit" INT TERM
wait
