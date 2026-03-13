# Multi-Drone Search Dashboard

Real-time web interface for monitoring and controlling the multi-drone aerial search system.

## Features

- 🗺️ **Interactive Map**: Real-time drone positions and search zones
- 📍 **Detection Markers**: View all detected objects on the map
- ✈️ **Drone Status**: Live status cards for each drone (position, battery, altitude)
- 🎮 **Mission Control**: Submit search commands via natural language
- 📊 **System Metrics**: Overall system status and statistics
- 🔄 **Auto-refresh**: Real-time updates every 2 seconds

## Quick Start

### 1. Start the backend services (if not already running)

```bash
# Terminal 1: PX4 + Gazebo
./launch_3_drones.sh

# Terminal 2: ROS2 Bridge
cd simulation && ./launch_ros_bridge.sh

# Terminal 3: All services (gateway, planner, agents)
./start_services.sh
```

### 2. Start the dashboard

```bash
# Terminal 4: Dashboard
./start_dashboard.sh
```

The dashboard will open at: **http://localhost:8501**

## Usage

### Search for Objects

1. In the sidebar, enter a search command:
   - "search for vehicles in zone A"
   - "find people in zone B"
   - "locate trucks in all zones"

2. Adjust the confidence threshold (default: 0.5)

3. Click "🚀 Start Search"

4. Watch the map as drones fly their search patterns

5. Detections will appear as orange markers on the map

### Monitor Drones

The right panel shows real-time status for each drone:
- Current status (idle/flying/searching/landing)
- GPS position
- Altitude
- Battery level
- Last update timestamp

### View Detections

The bottom-left panel lists all recent detections:
- Object type (car, person, truck, etc.)
- Confidence score
- Detection location
- Timestamp
- Which drone made the detection

## API Endpoints (Backend)

The dashboard uses these API endpoints:

```
GET  /api/drones/status           - All drone statuses
GET  /api/drones/{id}/status      - Single drone status
GET  /api/detections              - All detections
GET  /api/detections/{zone}       - Detections by zone
GET  /api/system/status           - System overview
POST /v1/search                   - Submit search command
```

## Configuration

Edit `frontend/dashboard.py` to customize:

```python
GATEWAY_URL = "http://localhost:8080"  # Backend API URL
REFRESH_INTERVAL = 2                    # Auto-refresh interval (seconds)
```

## Remote Access

To access the dashboard from another computer:

```bash
# On the server, find the IP address
hostname -I  # e.g., 10.229.117.35

# On another computer, open browser to:
http://10.229.117.35:8501
```

## Troubleshooting

**Dashboard not loading?**
- Check if backend is running: `curl http://localhost:8080/health`
- Check logs: Look for errors in the terminal

**No drone data showing?**
- Drones start in "idle" state with default positions
- Data will update when a search mission is active

**Map not displaying?**
- Streamlit-folium requires a working internet connection
- Try refreshing the page

**Auto-refresh not working?**
- Check the "Auto-refresh" checkbox in the sidebar
- Manual refresh: Click "🔄 Manual Refresh" button

## Development

### Add new features

Edit `frontend/dashboard.py`:
- Add new metrics in the sidebar
- Customize the map (change colors, icons, etc.)
- Add charts with `st.line_chart()` or `st.bar_chart()`

### Add new API endpoints

Edit `services/gateway/api/status.py`:
- Add new routes with `@router.get()` or `@router.post()`
- Update the data models as needed

## Screenshots

### Main Dashboard
- Left: Interactive map with drones and detections
- Right: Real-time drone status cards
- Sidebar: Mission control and system metrics

### Features Shown
- Zone boundaries (A, B, C)
- Drone markers (colored by zone)
- Detection markers (orange)
- Live status updates
