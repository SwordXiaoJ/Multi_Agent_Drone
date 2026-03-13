#!/usr/bin/env python3
"""
Multi-Drone Search System - Streamlit Dashboard
Real-time monitoring and control interface
"""

import streamlit as st
import requests
import folium
from streamlit_folium import st_folium
from datetime import datetime
import time
import json
import sys
import os

# Add parent directory to path to import config
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# Configuration
GATEWAY_URL = "http://localhost:8080"
VIDEO_STREAM_URL = "http://localhost:8081"
REFRESH_INTERVAL = 2  # seconds

# Import zone configuration from project config
try:
    from config.drone_config import ZONES as ZONE_CONFIG
    ZONES = {
        "A": {
            "center": (ZONE_CONFIG["A"].center_lat, ZONE_CONFIG["A"].center_lon),
            "radius": ZONE_CONFIG["A"].radius_m,
            "color": "red"
        },
        "B": {
            "center": (ZONE_CONFIG["B"].center_lat, ZONE_CONFIG["B"].center_lon),
            "radius": ZONE_CONFIG["B"].radius_m,
            "color": "blue"
        },
        "C": {
            "center": (ZONE_CONFIG["C"].center_lat, ZONE_CONFIG["C"].center_lon),
            "radius": ZONE_CONFIG["C"].radius_m,
            "color": "green"
        },
    }
except ImportError:
    # Fallback if config can't be imported
    st.warning("Could not import zone config, using defaults")
    ZONES = {
        "A": {"center": (47.39860, 8.5456), "radius": 40.0, "color": "red"},
        "B": {"center": (47.39770, 8.5456), "radius": 40.0, "color": "blue"},
        "C": {"center": (47.39680, 8.5456), "radius": 40.0, "color": "green"},
    }

# Page config
st.set_page_config(
    page_title="Multi-Drone Search Dashboard",
    page_icon="🚁",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Custom CSS
st.markdown("""
<style>
    .stMetric {
        background-color: #f0f2f6;
        padding: 10px;
        border-radius: 5px;
    }
    .status-flying { color: #00ff00; }
    .status-idle { color: #888888; }
    .status-offline { color: #ff0000; }
</style>
""", unsafe_allow_html=True)


def fetch_api(endpoint):
    """Fetch data from API."""
    try:
        response = requests.get(f"{GATEWAY_URL}{endpoint}", timeout=5)
        if response.status_code == 200:
            return response.json()
        return None
    except Exception as e:
        st.error(f"API Error: {e}")
        return None


def post_api(endpoint, data, timeout=60):
    """Post data to API."""
    try:
        response = requests.post(
            f"{GATEWAY_URL}{endpoint}",
            json=data,
            timeout=timeout,
        )
        return response.json()
    except Exception as e:
        st.error(f"API Error: {e}")
        return None


def create_map(drones, detections):
    """Create Folium map with drones and detections."""
    # Center map on Zone B (middle zone)
    zone_b_center = ZONES["B"]["center"]
    m = folium.Map(
        location=list(zone_b_center),
        zoom_start=16,
        tiles=None,  # We'll add custom tiles below
    )

    # Add multiple tile layers (similar to QGroundControl)
    # 1. Google Satellite (like QGC default)
    folium.TileLayer(
        tiles="https://mt1.google.com/vt/lyrs=s&x={x}&y={y}&z={z}",
        attr="Google",
        name="卫星图 (Google Satellite)",
        overlay=False,
        control=True,
    ).add_to(m)

    # 2. Google Hybrid (satellite + roads)
    folium.TileLayer(
        tiles="https://mt1.google.com/vt/lyrs=y&x={x}&y={y}&z={z}",
        attr="Google",
        name="混合图 (Satellite + Roads)",
        overlay=False,
        control=True,
    ).add_to(m)

    # 3. OpenStreetMap (default, free)
    folium.TileLayer(
        tiles="OpenStreetMap",
        name="街道图 (OpenStreetMap)",
        overlay=False,
        control=True,
        show=False,  # Not default
    ).add_to(m)

    # 4. Esri World Imagery (high quality satellite)
    folium.TileLayer(
        tiles="https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}",
        attr="Esri",
        name="高清卫星 (Esri Satellite)",
        overlay=False,
        control=True,
        show=False,
    ).add_to(m)

    # Add layer control (switch between map types)
    folium.LayerControl(position='topright').add_to(m)

    # Add zone boundaries
    for zone_name, zone_info in ZONES.items():
        lat, lon = zone_info["center"]
        radius = zone_info.get("radius", 40.0)  # Default 40m if not specified

        folium.Circle(
            location=[lat, lon],
            radius=radius,
            popup=f"Zone {zone_name}",
            color=zone_info["color"],
            fill=True,
            fillOpacity=0.1,
        ).add_to(m)

        folium.Marker(
            location=[lat, lon],
            popup=f"Zone {zone_name}",
            icon=folium.DivIcon(html=f"""
                <div style="font-size: 20pt; color: {zone_info['color']}; font-weight: bold;">
                    {zone_name}
                </div>
            """)
        ).add_to(m)

    # Add drone markers
    drone_icons = {
        "Alpha": {"icon": "plane", "color": "red"},
        "Bravo": {"icon": "plane", "color": "blue"},
        "Charlie": {"icon": "plane", "color": "green"},
    }

    for drone in drones:
        if drone.get("latitude") and drone.get("longitude"):
            icon_info = drone_icons.get(drone["name"], {"icon": "plane", "color": "gray"})

            popup_html = f"""
            <b>{drone['name']}</b><br>
            Status: {drone['status']}<br>
            Zone: {drone['zone']}<br>
            Alt: {drone.get('altitude', 0):.1f}m<br>
            Battery: {drone.get('battery', 0):.0f}%
            """

            folium.Marker(
                location=[drone["latitude"], drone["longitude"]],
                popup=popup_html,
                tooltip=drone["name"],
                icon=folium.Icon(
                    color=icon_info["color"],
                    icon=icon_info["icon"],
                    prefix="fa",
                ),
            ).add_to(m)

    # Add detection markers
    for det in detections:
        folium.Marker(
            location=[det["latitude"], det["longitude"]],
            popup=f"""
            <b>{det['object_type']}</b><br>
            Confidence: {det['confidence']:.1%}<br>
            Detected by: {det['drone_id'].split('-')[1].title()}<br>
            Time: {det['timestamp'].split('T')[1][:8]}
            """,
            icon=folium.Icon(color="orange", icon="info-sign"),
        ).add_to(m)

    return m


# Header
st.title("🚁 Multi-Drone Search Dashboard")
st.markdown("Real-time monitoring and control for aerial search missions")

# Sidebar - Control Panel
with st.sidebar:
    st.header("🎮 Mission Control")

    # Search prompt input
    search_prompt = st.text_input(
        "Search Command",
        placeholder="e.g., search for vehicles in zone A",
        help="Enter natural language search command"
    )

    confidence_threshold = st.slider(
        "Min Confidence",
        min_value=0.0,
        max_value=1.0,
        value=0.08,
        step=0.05,
        help="Minimum detection confidence threshold"
    )

    col1, col2 = st.columns(2)
    with col1:
        if st.button("🚀 Start Search", type="primary", use_container_width=True):
            if search_prompt:
                with st.spinner("Executing mission... (this may take several minutes)"):
                    # 30 minute timeout to match backend mission timeout
                    result = post_api("/v1/search", {
                        "prompt": search_prompt,
                        "min_confidence": confidence_threshold,
                    }, timeout=1800)
                    if result:
                        st.success("Mission completed!")
                        st.json(result)
            else:
                st.warning("Please enter a search command")

    with col2:
        if st.button("🛑 Stop", use_container_width=True):
            st.warning("Stop functionality not yet implemented")

    st.divider()

    # System status
    st.header("📊 System Status")
    system_status = fetch_api("/api/system/status")
    if system_status:
        st.metric("Active Drones", f"{system_status['active_drones']}/{system_status['total_drones']}")
        st.metric("Total Detections", system_status['total_detections'])
        st.metric("Mission Status", system_status['mission_status'].upper())
        st.metric("Uptime", f"{system_status['uptime_seconds']:.0f}s")

    st.divider()

    # Auto-refresh toggle
    auto_refresh = st.checkbox("Auto-refresh", value=True)
    if auto_refresh:
        st.info(f"Refreshing every {REFRESH_INTERVAL}s")

# Main content area
col1, col2 = st.columns([2, 1])

with col1:
    st.header("🗺️ Mission Map")

    # Fetch data
    drones = fetch_api("/api/drones/status") or []
    detections = fetch_api("/api/detections?limit=50") or []

    # Create and display map
    m = create_map(drones, detections)
    # Use returned_objects to prevent map reset on user interaction
    map_data = st_folium(
        m,
        width=800,
        height=500,
        returned_objects=[],  # Don't return map state (prevents unwanted refreshes)
        key="mission_map"  # Unique key to maintain map state
    )

    # Detection list
    st.subheader("📍 Recent Detections")
    if detections:
        for det in detections[:10]:
            with st.expander(
                f"🎯 {det['object_type'].upper()} - Confidence: {det['confidence']:.1%} - Zone {det['zone']}"
            ):
                st.write(f"**Detected by:** {det['drone_id'].split('-')[1].title()}")
                st.write(f"**Location:** ({det['latitude']:.6f}, {det['longitude']:.6f})")
                st.write(f"**Time:** {det['timestamp']}")
    else:
        st.info("No detections yet")

with col2:
    st.header("✈️ Drone Status")

    # Drone status cards
    for drone in drones:
        status_color = {
            "flying": "🟢",
            "searching": "🟢",
            "idle": "🟡",
            "landing": "🟠",
            "offline": "🔴",
        }.get(drone["status"], "⚪")

        with st.container():
            st.markdown(f"### {status_color} {drone['name']} - Zone {drone['zone']}")

            col_a, col_b = st.columns(2)
            with col_a:
                st.metric("Status", drone["status"].upper())
                st.metric("Altitude", f"{drone.get('altitude', 0):.1f}m")
            with col_b:
                st.metric("Battery", f"{drone.get('battery', 0):.0f}%")
                st.metric("GPS", f"{drone.get('latitude', 0):.4f}" if drone.get('latitude') else "N/A")

            st.caption(f"Last update: {drone['last_update'].split('T')[1][:8] if 'T' in drone['last_update'] else drone['last_update']}")
            st.divider()

# Camera Feeds Section
st.markdown("---")
st.header("📹 Live Camera Feeds")

cam_col1, cam_col2, cam_col3 = st.columns(3)

with cam_col1:
    st.subheader("🔴 Alpha")
    st.markdown(
        f'<img src="{VIDEO_STREAM_URL}/stream/alpha" width="100%" style="border-radius: 5px;">',
        unsafe_allow_html=True
    )
    st.caption("Zone A - Real-time MJPEG stream")

with cam_col2:
    st.subheader("🔵 Bravo")
    st.markdown(
        f'<img src="{VIDEO_STREAM_URL}/stream/bravo" width="100%" style="border-radius: 5px;">',
        unsafe_allow_html=True
    )
    st.caption("Zone B - Real-time MJPEG stream")

with cam_col3:
    st.subheader("🟢 Charlie")
    st.markdown(
        f'<img src="{VIDEO_STREAM_URL}/stream/charlie" width="100%" style="border-radius: 5px;">',
        unsafe_allow_html=True
    )
    st.caption("Zone C - Real-time MJPEG stream")

# Footer
st.markdown("---")
col1, col2, col3 = st.columns(3)
with col1:
    st.caption(f"🕐 Last updated: {datetime.now().strftime('%H:%M:%S')}")
with col2:
    if st.button("🔄 Manual Refresh"):
        st.rerun()
with col3:
    st.caption(f"Gateway: {GATEWAY_URL}")

# Auto-refresh
if auto_refresh:
    time.sleep(REFRESH_INTERVAL)
    st.rerun()
