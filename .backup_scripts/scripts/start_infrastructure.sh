#!/bin/bash
# Start infrastructure services.
#
# Usage:
#   ./start_infrastructure.sh              # SLIM only (default)
#   ./start_infrastructure.sh --with-nats  # SLIM + NATS
#   ./start_infrastructure.sh --nats-only  # NATS only (no SLIM)
#   ./start_infrastructure.sh --full       # SLIM + NATS + Observability
set -e
cd "$(dirname "$0")/../infrastructure"

echo "Starting infrastructure..."

case "${1:-}" in
    --with-nats)
        docker-compose --profile nats up -d
        echo "Started: SLIM + NATS"
        echo "  SLIM Dataplane: http://localhost:46357"
        echo "  SLIM Controller: http://localhost:46358"
        echo "  NATS: nats://localhost:4222"
        echo "  NATS Monitor: http://localhost:8222"
        ;;
    --nats-only)
        docker-compose --profile nats up -d nats
        echo "Started: NATS"
        echo "  NATS: nats://localhost:4222"
        echo "  NATS Monitor: http://localhost:8222"
        ;;
    --full)
        docker-compose --profile nats --profile observability up -d
        echo "Started: SLIM + NATS + Observability"
        echo "  SLIM Dataplane: http://localhost:46357"
        echo "  NATS: nats://localhost:4222"
        echo "  OTel: http://localhost:4318"
        echo "  Grafana: http://localhost:3001"
        ;;
    *)
        docker-compose up -d slim
        echo "Started: SLIM"
        echo "  SLIM Dataplane: http://localhost:46357"
        echo "  SLIM Controller: http://localhost:46358"
        ;;
esac
