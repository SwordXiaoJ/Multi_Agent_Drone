#!/bin/bash
# Start the planner service.
set -e
cd "$(dirname "$0")/.."
if [ -f ".venv/bin/activate" ]; then source .venv/bin/activate; fi
source .env 2>/dev/null || true

echo "Starting Planner Service on port ${PLANNER_PORT:-8083}..."
python3 -m services.planner.main
