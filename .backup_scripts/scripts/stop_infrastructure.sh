#!/bin/bash
# Stop infrastructure services.
set -e
cd "$(dirname "$0")/../infrastructure"

echo "Stopping infrastructure..."
docker-compose down
echo "All infrastructure services stopped."
