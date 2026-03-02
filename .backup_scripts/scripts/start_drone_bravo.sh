#!/bin/bash
# Start Drone Bravo agent.
set -e
cd "$(dirname "$0")/.."
if [ -f ".venv/bin/activate" ]; then source .venv/bin/activate; fi
source .env 2>/dev/null || true

echo "Starting Drone Bravo (Zone B) on port ${DRONE_BRAVO_HTTP_PORT:-9002}..."
python3 -m agents.drone_bravo.main
