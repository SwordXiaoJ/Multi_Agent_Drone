# Multi-Agent Drone Search System

Multi-drone collaborative search system based on PX4 + Gazebo + ROS2 + YOLO.

## System Architecture

```
Gazebo Sim → ROS2 Bridge → Image Relay → Drone Agents → Planner → Gateway
    ↓         (Camera)      (Python 3.10)  (Python 3.12)     ↓        ↓
 PX4 SITL                                                   LLM      API
```

📊 **Detailed Architecture Diagrams**: See [DIAGRAMS.md](DIAGRAMS.md) for visual system architecture, data flow, and agent communication diagrams (Mermaid format).

**Tech Stack**: Gazebo Harmonic, PX4, ROS2 Humble, YOLO v8, LangGraph, AGNTCY A2A SDK
**Requirements**: Ubuntu 22.04, 16GB+ RAM, Python 3.10 + 3.12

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

# Python 3.12
sudo add-apt-repository -y ppa:deadsnakes/ppa
sudo apt install -y python3.12 python3.12-venv python3.10-venv

# PX4-Autopilot (skip if already exists)
cd ~/multi_drone/PX4-Autopilot
bash ./Tools/setup/ubuntu.sh
make px4_sitl gz_x500_depth
```

### 2. Configure Project (5 min)

```bash
cd ~/multi_drone/Multi_Agent_Drone

# One-click setup Python environments
./setup.sh

# Configure API Key
nano .env  # Set OPENAI_API_KEY=your-key-here

# Verify environment
./check_env.sh  # Should show "All checks passed"
```

### 3. Launch System (3 terminals)

```bash
# Terminal 1: PX4 + Gazebo
./launch_3_drones.sh

# Terminal 2: ROS2 Bridge (wait for Gazebo to start)
cd simulation && ./launch_ros_bridge.sh

# Terminal 3: Start services (wait for bridge ready)
./start_services.sh
```

### 4. Test

```bash
curl -X POST http://localhost:8080/v1/search \
  -H 'Content-Type: application/json' \
  -d '{"prompt": "search for vehicles in zone A"}'
```

### 5. Stop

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
| `stop_all.sh --all` | Stop everything | When done |

---

## Project Structure

```
Multi_Agent_Drone/
├── agents/           # 3 drone agents (alpha/bravo/charlie)
├── services/         # Gateway (8080), Planner (8083)
├── simulation/       # image_relay.py, launch_ros_bridge.sh, models/, worlds/
├── shared/           # schemas, discovery, a2a_transport
├── config/           # llm_config, drone_config
├── .venv/            # Python 3.12 main environment
├── .venv_ros/        # Python 3.10 ROS environment
└── *.sh              # Launch scripts
```

---

## Two Virtual Environments Explained

**Why two environments?**
- `.venv` (Python 3.12): Main application, better performance (15-20% faster)
- `.venv_ros` (Python 3.10): ROS2 bridge only, because ROS2 Humble only supports Python 3.10

**How to simplify to single environment?**
```bash
rm -rf .venv
python3.10 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
# Modify start_services.sh to use .venv for all paths
```
(15-20% performance loss, but simpler maintenance)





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

