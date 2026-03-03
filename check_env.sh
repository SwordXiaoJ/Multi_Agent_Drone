#!/bin/bash
# 环境检查脚本
# 用法: ./check_env.sh

echo "============================================"
echo "Multi-Drone System - Environment Check"
echo "============================================"
echo ""

PASS=0
FAIL=0

# 检查函数
check_command() {
    if command -v $1 &> /dev/null; then
        echo "✓ $2: $(command -v $1)"
        ((PASS++))
        return 0
    else
        echo "✗ $2: NOT FOUND"
        ((FAIL++))
        return 1
    fi
}

check_file() {
    if [ -f "$1" ]; then
        echo "✓ $2: $1"
        ((PASS++))
        return 0
    else
        echo "✗ $2: NOT FOUND"
        ((FAIL++))
        return 1
    fi
}

check_dir() {
    if [ -d "$1" ]; then
        echo "✓ $2: $1"
        ((PASS++))
        return 0
    else
        echo "✗ $2: NOT FOUND"
        ((FAIL++))
        return 1
    fi
}

# === System Dependencies ===
echo "[1] System Dependencies"
check_command python3.10 "Python 3.10"
check_command python3.12 "Python 3.12"
check_command gz "Gazebo Harmonic"

# ROS2
if [ -f "/opt/ros/humble/setup.bash" ]; then
    echo "✓ ROS2 Humble: /opt/ros/humble"
    ((PASS++))
else
    echo "✗ ROS2 Humble: NOT FOUND"
    ((FAIL++))
fi

echo ""

# === PX4 ===
echo "[2] PX4-Autopilot"
PX4_DIR="${PX4_AUTOPILOT_PATH:-$HOME/PX4-Autopilot}"
check_dir "$PX4_DIR" "PX4 Directory"
check_file "$PX4_DIR/build/px4_sitl_default/bin/px4" "PX4 Binary"

echo ""

# === Python Environments ===
echo "[3] Python Virtual Environments"
check_dir ".venv" "Main Environment (.venv)"
check_dir ".venv_ros" "ROS Environment (.venv_ros)"

if [ -d ".venv" ]; then
    VENV_PYTHON=$(.venv/bin/python --version 2>&1)
    echo "  └─ Version: $VENV_PYTHON"
fi

if [ -d ".venv_ros" ]; then
    VENV_ROS_PYTHON=$(.venv_ros/bin/python --version 2>&1)
    echo "  └─ Version: $VENV_ROS_PYTHON"
fi

echo ""

# === Configuration ===
echo "[4] Configuration Files"
check_file ".env" "Environment Config (.env)"
check_file "requirements.txt" "Requirements File"

if [ -f ".env" ]; then
    if grep -q "OPENAI_API_KEY=your-openai-api-key-here" .env; then
        echo "  ⚠ WARNING: OPENAI_API_KEY not configured in .env"
    else
        echo "  ✓ API Key configured"
    fi
fi

echo ""

# === Core Scripts ===
echo "[5] Core Scripts"
check_file "launch_3_drones.sh" "PX4 Launcher"
check_file "simulation/launch_ros_bridge.sh" "ROS Bridge Launcher"
check_file "start_services.sh" "Service Launcher"
check_file "stop_all.sh" "Stop Script"

echo ""

# === Python Dependencies ===
echo "[6] Python Dependencies (Main Environment)"
if [ -d ".venv" ]; then
    source .venv/bin/activate

    DEPS=("mavsdk" "ultralytics" "fastapi" "langgraph" "anthropic")
    for dep in "${DEPS[@]}"; do
        if python -c "import $dep" 2>/dev/null; then
            VERSION=$(python -c "import $dep; print(getattr($dep, '__version__', 'unknown'))" 2>/dev/null)
            echo "✓ $dep: $VERSION"
            ((PASS++))
        else
            echo "✗ $dep: NOT INSTALLED"
            ((FAIL++))
        fi
    done

    deactivate
else
    echo "✗ Cannot check: .venv not found"
    FAIL=$((FAIL + ${#DEPS[@]}))
fi

echo ""

# === Python Dependencies (ROS Environment) ===
echo "[7] Python Dependencies (ROS Environment)"
if [ -d ".venv_ros" ]; then
    source .venv_ros/bin/activate
    source /opt/ros/humble/setup.bash 2>/dev/null || true

    ROS_DEPS=("rclpy" "cv_bridge" "cv2" "numpy")
    for dep in "${ROS_DEPS[@]}"; do
        if python -c "import $dep" 2>/dev/null; then
            VERSION=$(python -c "import $dep; print(getattr($dep, '__version__', 'unknown'))" 2>/dev/null)
            echo "✓ $dep: $VERSION"
            ((PASS++))
        else
            echo "✗ $dep: NOT INSTALLED"
            ((FAIL++))
        fi
    done

    deactivate
else
    echo "✗ Cannot check: .venv_ros not found"
    FAIL=$((FAIL + ${#ROS_DEPS[@]}))
fi

echo ""

# === Summary ===
echo "============================================"
echo "Summary"
echo "============================================"
echo "Passed: $PASS"
echo "Failed: $FAIL"
echo ""

if [ $FAIL -eq 0 ]; then
    echo "✓ All checks passed! Environment is ready."
    echo ""
    echo "Next steps:"
    echo "  1. Start PX4: ./launch_3_drones.sh"
    echo "  2. Start ROS Bridge: cd simulation && ./launch_ros_bridge.sh"
    echo "  3. Start Services: ./start_services.sh"
    exit 0
else
    echo "✗ Some checks failed. Please fix the issues above."
    echo ""
    echo "Common fixes:"
    echo "  - Missing Python deps: source .venv/bin/activate && pip install -r requirements.txt"
    echo "  - Missing ROS2: sudo apt install ros-humble-desktop"
    echo "  - Missing Gazebo: sudo apt install gz-harmonic"
    echo "  - Missing PX4: cd ~ && git clone https://github.com/PX4/PX4-Autopilot.git --recursive"
    exit 1
fi
