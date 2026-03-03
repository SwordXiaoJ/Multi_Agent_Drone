#!/bin/bash
# Quick environment setup script
# Usage: ./setup.sh

set -e

echo "============================================"
echo "Multi-Drone Search System - Environment Setup"
echo "============================================"
echo ""

# Check Python versions
echo "[1/4] Checking Python versions..."
if ! command -v python3.10 &> /dev/null; then
    echo "ERROR: Python 3.10 not found. Install: sudo apt install python3.10 python3.10-venv"
    exit 1
fi

if ! command -v python3.12 &> /dev/null; then
    echo "ERROR: Python 3.12 not found. Install: sudo add-apt-repository ppa:deadsnakes/ppa && sudo apt install python3.12 python3.12-venv"
    exit 1
fi

echo "  ✓ Python 3.10: $(python3.10 --version)"
echo "  ✓ Python 3.12: $(python3.12 --version)"

# Create main virtual environment
echo ""
echo "[2/4] Creating .venv (Python 3.12)..."
if [ -d ".venv" ]; then
    echo "  ⚠ .venv already exists, skipping..."
else
    python3.12 -m venv .venv
    source .venv/bin/activate
    pip install --upgrade pip -q
    pip install -e .
    deactivate
    echo "  ✓ .venv created"
fi

# Create ROS2 virtual environment
echo ""
echo "[3/4] Creating .venv_ros (Python 3.10)..."
if [ -d ".venv_ros" ]; then
    echo "  ⚠ .venv_ros already exists, skipping..."
else
    python3.10 -m venv .venv_ros --system-site-packages
    source .venv_ros/bin/activate
    pip install --upgrade pip -q
    pip install opencv-python numpy
    deactivate
    echo "  ✓ .venv_ros created"
fi

# Configure .env
echo ""
echo "[4/4] Setting up environment variables..."
if [ -f ".env" ]; then
    echo "  ⚠ .env already exists, skipping..."
else
    cp .env.example .env
    echo "  ✓ .env created from .env.example"
    echo ""
    echo "  ⚠ IMPORTANT: Edit .env and add your API keys:"
    echo "     nano .env"
    echo "     # Set OPENAI_API_KEY=your-key-here"
fi

echo ""
echo "============================================"
echo "Setup Complete!"
echo "============================================"
echo ""
echo "Next steps:"
echo "  1. Edit .env file: nano .env"
echo "  2. Set your OPENAI_API_KEY (or other LLM provider)"
echo "  3. Start the system:"
echo ""
echo "     # Terminal 1: Start PX4 + Gazebo"
echo "     ./launch_3_drones.sh"
echo ""
echo "     # Terminal 2: Start ROS2 bridge"
echo "     cd simulation && ./launch_ros_bridge.sh"
echo ""
echo "     # Terminal 3: Start all services"
echo "     ./start_services.sh"
echo ""
echo "For Mock mode (no simulation):"
echo "  1. Set MOCK_MODE=true in .env"
echo "  2. Run: ./start_services.sh"
echo ""
echo "Read README.md for detailed documentation."
echo "============================================"
