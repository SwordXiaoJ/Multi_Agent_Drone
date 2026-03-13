# Multi-Agent Drone Search System

Multi-drone collaborative search system based on PX4 + Gazebo + ROS2 + YOLO.

## System Architecture

```
Gazebo Sim → ROS2 Bridge → image_relay.py (ZeroMQ PUB) → Agents (ZeroMQ SUB) → Planner → Gateway
    ↓         (Camera)       (Python 3.10)                (Python 3.12)           ↓        ↓
 PX4 SITL                   .venv_ros                     .venv                  LLM      API
```

📊 **Detailed Architecture Diagrams**: See [DIAGRAMS.md](DIAGRAMS.md) for visual system architecture, data flow, and agent communication diagrams (Mermaid format).

**Tech Stack**: Gazebo Harmonic, PX4, ROS2 Humble, YOLO v8, LangGraph, AGNTCY A2A SDK, ZeroMQ
**Requirements**: Ubuntu 22.04, 16GB+ RAM, **Dual Python environments** (3.10 for ROS2, 3.12 for agents)

---

## Quick Start (10 minutes)

### 1. Install System Dependencies (First time, 45 min)

```bash
# ROS2 Humble
sudo apt install -y software-properties-common curl
sudo curl -sSL https://raw.githubusercontent.com/ros/rosdistro/master/ros.key \
  -o /usr/share/keyrings/ros-archive-keyring.gpg
echo "deb [signed-by=/usr/share/keyrings/ros-archive-keyring.gpg] \
  http://packages.ros.org/ros2/ubuntu $(lsb_release -cs) main" \
  | sudo tee /etc/apt/sources.list.d/ros2.list > /dev/null
sudo apt update
sudo apt install -y ros-humble-desktop ros-humble-ros-gz-bridge ros-humble-ros-gz-image

# Gazebo Harmonic
sudo wget https://packages.osrfoundation.org/gazebo.gpg \
  -O /usr/share/keyrings/pkgs-osrf-archive-keyring.gpg
echo "deb [signed-by=/usr/share/keyrings/pkgs-osrf-archive-keyring.gpg] \
  http://packages.osrfoundation.org/gazebo/ubuntu-stable $(lsb_release -cs) main" \
  | sudo tee /etc/apt/sources.list.d/gazebo-stable.list > /dev/null
sudo apt update && sudo apt install -y gz-harmonic

# Python 3.10 + 3.12
sudo apt install -y python3.10 python3.10-venv python3.12 python3.12-venv

# PX4-Autopilot (skip if already exists)
cd ~/multi_drone/PX4-Autopilot
bash ./Tools/setup/ubuntu.sh
make px4_sitl gz_x500_depth
```

### 2. Configure Project (5 min)

```bash
cd ~/multi_drone/Multi_Agent_Drone

# One-click setup - creates TWO Python environments:
# .venv_ros (Python 3.10) - for ROS2 + image_relay.py
# .venv (Python 3.12) - for agents + LangGraph + AGNTCY SDK
./setup.sh

# Configure API Key
nano .env  # Set OPENAI_API_KEY=your-key-here

# Verify environment
./check_env.sh  # Should show "All checks passed"
```

### 3. Launch System (4 terminals)

```bash
# Terminal 1: PX4 + Gazebo
./launch_3_drones.sh

# Terminal 2: ROS2 Bridge (wait for Gazebo to start)
cd simulation && ./launch_ros_bridge.sh

# Terminal 3: Start all services (wait for bridge ready)
# Includes: image_relay (ZeroMQ), 3 agents, planner, gateway
./start_services.sh

# Terminal 4: Web Dashboard (optional but recommended!)
./start_dashboard.sh
```

### 4. Access Dashboard

Open browser to: **http://localhost:8501**

**Features:**
- 🗺️ Real-time map with drone positions and detections
- 🎮 Mission control - submit search commands
- ✈️ Live drone status (position, battery, altitude)
- 📍 Detection markers on map
- 📊 System metrics and statistics

### 5. Test (API)

```bash
curl -X POST http://localhost:8080/v1/search \
  -H 'Content-Type: application/json' \
  -d '{"prompt": "search for vehicles in zone A"}'
```

### 6. Stop

```bash
./stop_all.sh --all
```

---

## Mock Mode (No simulation, quick test)

```bash
echo "MOCK_MODE=true" >> .env
./start_services.sh
curl -X POST http://localhost:8080/v1/search \
  -H 'Content-Type: application/json' \
  -d '{"prompt": "find tanks"}'
```

---

## Core Scripts

| Script | Purpose | When to Use |
|--------|---------|-------------|
| `setup.sh` | One-click Python env setup | First install |
| `check_env.sh` | Environment diagnostics (21 checks) | Troubleshooting |
| `launch_3_drones.sh` | Launch PX4 + Gazebo | Step 1 |
| `simulation/launch_ros_bridge.sh` | ROS2 bridge | Step 2 |
| `start_services.sh` | Start all services | Step 3 |
| `start_dashboard.sh` | Start web dashboard (port 8501) | Step 4 (optional) |
| `stop_all.sh --all` | Stop everything | When done |

---

## Project Structure

```
Multi_Agent_Drone/
├── agents/           # 3 drone agents (alpha/bravo/charlie) using ZeroMQ
├── services/         # Gateway (8080), Planner (8083)
├── simulation/       # image_relay.py (ZeroMQ publisher), launch_ros_bridge.sh, models/, worlds/
├── frontend/         # Streamlit web dashboard (8501)
│   ├── dashboard.py  # Main dashboard application
│   └── README.md     # Dashboard documentation
├── shared/           # schemas, discovery, a2a_transport
├── config/           # llm_config, drone_config
├── .venv/            # Python 3.12 - agents, planner, gateway, dashboard
├── .venv_ros/        # Python 3.10 - ROS2 + image_relay.py
└── *.sh              # Launch scripts
```

---

## Dual Python Environment Architecture (ZeroMQ Optimized)

**Why Two Environments?**
- ⚡ **ROS2 Humble** requires Python 3.10 (hardcoded in compiled C extensions)
- ⚡ **agntcy-app-sdk** requires Python 3.12+ (all versions ≥0.4.0)
- 🔧 **Solution**: ZeroMQ bridge between the two environments

**Architecture Benefits:**
- ✅ **3x faster**: Latency reduced from ~50ms to ~17ms (in-memory vs disk I/O)
- ✅ **No disk I/O**: Images transmitted via ZeroMQ (tcp://127.0.0.1:5555-5557)
- ✅ **Clean separation**: ROS2 and agents are independent
- ✅ **Best of both worlds**: Optimal Python version for each component

**Environment Details:**
```
.venv_ros (Python 3.10)          .venv (Python 3.12)
├── rclpy                        ├── agntcy-app-sdk (≥3.12 required)
├── cv_bridge                    ├── langgraph
├── pyzmq (publisher)            ├── pyzmq (subscriber)
└── image_relay.py               ├── ultralytics (YOLO)
                                 └── agents/services/
```

**Data Flow:**
```
ROS2 Camera Topic → image_relay.py → ZeroMQ (in-memory) → camera_feed.py → YOLO
   (Python 3.10)                                            (Python 3.12)
```





---

## Why Not Single Environment?

**Attempted Solutions (All Failed):**

❌ **Option 1: Python 3.10 only**
```
Problem: agntcy-app-sdk requires Python >=3.12
ERROR: Could not find a version that satisfies the requirement agntcy-app-sdk
```

❌ **Option 2: Python 3.12 only**
```
Problem: ROS2 rclpy compiled against libpython3.10.so
ModuleNotFoundError: No module named 'rclpy._rclpy_pybind11'
The C extension '_rclpy_pybind11.cpython-310-x86_64-linux-gnu.so' requires Python 3.10
```

❌ **Option 3: Upgrade to ROS2 Jazzy (Python 3.12 support)**
```
Problem: Requires Ubuntu 24.04 (we're on 22.04)
Alternative: Rebuild ROS2 from source (takes 4+ hours, breaks system packages)
```

❌ **Option 4: Use Gazebo Transport Python API directly**
```
Problem: gz-transport also compiled against Python 3.10
Same libpython3.10.so dependency issue
```

✅ **Final Solution: ZeroMQ Bridge**
- Minimal code changes
- 3x performance improvement over file-based relay
- Both environments get their optimal Python version
- System remains stable on Ubuntu 22.04

---

## Configuration File (.env)

```bash
# LLM (Required)
OPENAI_API_KEY=sk-your-key-here
LLM_MODEL=openai/gpt-4o-mini

# Or use Claude
# LLM_MODEL=anthropic/claude-3-5-sonnet-20241022
# ANTHROPIC_API_KEY=sk-ant-your-key

# PX4 path
PX4_AUTOPILOT_PATH=/home/jian/multi_drone/PX4-Autopilot

# Mock mode (no simulation)
MOCK_MODE=false
```

---

## Development

### Modify search areas
`config/drone_config.py` → Edit `ZONES` dictionary

### Change YOLO model
`.env` → `YOLO_MODEL=yolov8m.pt`

### Add 4th drone
```bash
cp -r agents/drone_alpha agents/drone_delta
# Edit agents/drone_delta/card.py
# Update .env, launch_3_drones.sh, launch_ros_bridge.sh, start_services.sh
```

---

## SSH Remote Access

```bash
hostname -I  # Check IP: 10.229.117.35
# Access from other machine
curl -X POST http://10.229.117.35:8080/v1/search \
  -H 'Content-Type: application/json' \
  -d '{"prompt": "find vehicles"}'
```

---

