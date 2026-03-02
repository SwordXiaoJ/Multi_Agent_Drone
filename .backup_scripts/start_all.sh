#!/bin/bash
# Start all drone search system services.
#
# Usage:
#   ./start_all.sh              # SLIM transport + mock mode (default)
#   ./start_all.sh --with-sim   # Also start Gazebo + PX4 simulation
#   ./start_all.sh nats         # Use NATS transport instead of SLIM
#
# Prerequisites:
#   - Infrastructure running: ./scripts/start_infrastructure.sh
#   - .env configured: cp .env.example .env && edit .env

set -e
cd "$(dirname "$0")"

# Activate venv if it exists
if [ -f ".venv/bin/activate" ]; then
    source .venv/bin/activate
fi

# Export all .env variables so child processes (Python) inherit them
# This is critical: mission_executor.py reads MOCK_MODE at import time,
# before Python's load_dotenv() runs.
set -a
source .env 2>/dev/null || true
set +a

# Determine transport mode
SLIM_MODE="false"
SIM_REQUESTED="false"

for arg in "$@"; do
    case "$arg" in
        nats)
            export DEFAULT_MESSAGE_TRANSPORT=NATS
            export TRANSPORT_SERVER_ENDPOINT=nats://localhost:4222
            ;;
        --with-sim)
            SIM_REQUESTED="true"
            ;;
    esac
done

# Default to SLIM if not overridden
TRANSPORT=${DEFAULT_MESSAGE_TRANSPORT:-SLIM}

echo "============================================"
echo "Drone Search System - Starting All Services"
echo "  Transport: $TRANSPORT"
echo "  Mock Mode: ${MOCK_MODE:-true}"
echo "============================================"

# Start simulation if requested
if [ "$SIM_REQUESTED" == "true" ]; then
    echo ""
    echo "[SIM] Starting Gazebo + PX4 simulation..."
    bash scripts/start_simulation.sh &
    SIM_PID=$!
    echo "Waiting 20 seconds for simulation to start..."
    sleep 20
fi

# Start drone agents
echo ""
echo "[AGENTS] Starting drone agents..."
python3 -m agents.drone_alpha.main &
ALPHA_PID=$!
echo "  Drone Alpha started (PID: $ALPHA_PID)"

python3 -m agents.drone_bravo.main &
BRAVO_PID=$!
echo "  Drone Bravo started (PID: $BRAVO_PID)"

python3 -m agents.drone_charlie.main &
CHARLIE_PID=$!
echo "  Drone Charlie started (PID: $CHARLIE_PID)"

sleep 3

# Start planner
echo ""
echo "[PLANNER] Starting planner service..."
python3 -m services.planner.main &
PLANNER_PID=$!
echo "  Planner started (PID: $PLANNER_PID)"

sleep 2

# Start gateway
echo ""
echo "[GATEWAY] Starting gateway service..."
python3 -m services.gateway.main &
GATEWAY_PID=$!
echo "  Gateway started (PID: $GATEWAY_PID)"

echo ""
echo "============================================"
echo "All services started!"
echo ""
echo "  Gateway:  http://localhost:${GATEWAY_PORT:-8080}"
echo "  Planner:  http://localhost:${PLANNER_PORT:-8083}"
echo "  Alpha:    http://localhost:${DRONE_ALPHA_HTTP_PORT:-9001}"
echo "  Bravo:    http://localhost:${DRONE_BRAVO_HTTP_PORT:-9002}"
echo "  Charlie:  http://localhost:${DRONE_CHARLIE_HTTP_PORT:-9003}"
echo ""
echo "Example:"
echo "  curl -X POST http://localhost:8080/v1/search \\"
echo "    -H 'Content-Type: application/json' \\"
echo "    -d '{\"prompt\": \"find a tank in area A\"}'"
echo ""
echo "Press Ctrl+C to stop all."
echo "============================================"

trap "kill $ALPHA_PID $BRAVO_PID $CHARLIE_PID $PLANNER_PID $GATEWAY_PID ${SIM_PID:-} 2>/dev/null; exit" INT TERM
wait
