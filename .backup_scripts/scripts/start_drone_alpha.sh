#!/bin/bash
# Start Drone Alpha agent.
set -e
cd "$(dirname "$0")/.."
if [ -f ".venv/bin/activate" ]; then source .venv/bin/activate; fi
source .env 2>/dev/null || true

echo "Starting Drone Alpha (Zone A) on port ${DRONE_ALPHA_HTTP_PORT:-9001}..."
python3 -m agents.drone_alpha.main
