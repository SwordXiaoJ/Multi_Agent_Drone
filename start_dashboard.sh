#!/bin/bash
# Start Streamlit Dashboard for Multi-Drone Search System

echo "============================================"
echo "Starting Multi-Drone Dashboard"
echo "============================================"

# Check if .venv exists
if [ ! -d ".venv" ]; then
    echo "Error: .venv not found. Please run ./setup.sh first"
    exit 1
fi

# Activate virtual environment
source .venv/bin/activate

# Install frontend dependencies if not already installed
echo "Checking frontend dependencies..."
pip install -q -r frontend/requirements.txt

# Start Streamlit
echo ""
echo "Starting dashboard on http://localhost:8501"
echo "Press Ctrl+C to stop"
echo ""

streamlit run frontend/dashboard.py \
    --server.port 8501 \
    --server.address 0.0.0.0 \
    --browser.gatherUsageStats false
