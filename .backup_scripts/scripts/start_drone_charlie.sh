#!/bin/bash
# Start Drone Charlie agent.
set -e
cd "$(dirname "$0")/.."
if [ -f ".venv/bin/activate" ]; then source .venv/bin/activate; fi
source .env 2>/dev/null || true

echo "Starting Drone Charlie (Zone C) on port ${DRONE_CHARLIE_HTTP_PORT:-9003}..."
python3 -m agents.drone_charlie.main
