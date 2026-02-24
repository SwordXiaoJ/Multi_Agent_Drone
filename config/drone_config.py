"""
Drone and Zone Configuration

Defines the zone layout, PX4 instance mapping, and search defaults.
"""

import os
from shared.schemas.zone import Zone


# === Zone Definitions ===
ZONES = {
    "A": Zone(
        name="A",
        center_lat=47.3977,
        center_lon=8.5456,
        radius_m=200.0,
        assigned_drone="drone-alpha-search-001",
        description="Northern sector - open terrain"
    ),
    "B": Zone(
        name="B",
        center_lat=47.3967,
        center_lon=8.5456,
        radius_m=200.0,
        assigned_drone="drone-bravo-search-001",
        description="Central sector - mixed terrain"
    ),
    "C": Zone(
        name="C",
        center_lat=47.3957,
        center_lon=8.5456,
        radius_m=200.0,
        assigned_drone="drone-charlie-search-001",
        description="Southern sector - forested area"
    ),
}

# === PX4 SITL Instance Mapping ===
PX4_INSTANCES = {
    "drone-alpha-search-001": {
        "system_address": os.getenv("DRONE_ALPHA_SYSTEM_ADDRESS", "udp://:14540"),
        "grpc_port": int(os.getenv("DRONE_ALPHA_GRPC_PORT", "50051")),
        "http_port": int(os.getenv("DRONE_ALPHA_HTTP_PORT", "9001")),
        "camera_topic": "/drone_alpha/camera/image_raw",
    },
    "drone-bravo-search-001": {
        "system_address": os.getenv("DRONE_BRAVO_SYSTEM_ADDRESS", "udp://:14541"),
        "grpc_port": int(os.getenv("DRONE_BRAVO_GRPC_PORT", "50052")),
        "http_port": int(os.getenv("DRONE_BRAVO_HTTP_PORT", "9002")),
        "camera_topic": "/drone_bravo/camera/image_raw",
    },
    "drone-charlie-search-001": {
        "system_address": os.getenv("DRONE_CHARLIE_SYSTEM_ADDRESS", "udp://:14542"),
        "grpc_port": int(os.getenv("DRONE_CHARLIE_GRPC_PORT", "50053")),
        "http_port": int(os.getenv("DRONE_CHARLIE_HTTP_PORT", "9003")),
        "camera_topic": "/drone_charlie/camera/image_raw",
    },
}

# === Search Defaults ===
DEFAULT_SEARCH_ALTITUDE_M = float(os.getenv("DEFAULT_SEARCH_ALTITUDE_M", "20.0"))
DEFAULT_SEARCH_SPEED_MS = float(os.getenv("DEFAULT_SEARCH_SPEED_MS", "5.0"))
DEFAULT_SEARCH_PATTERN = os.getenv("DEFAULT_SEARCH_PATTERN", "lawnmower")

# === YOLO Detection ===
YOLO_MODEL_PATH = os.getenv("YOLO_MODEL", "yolov8n.pt")
YOLO_CONFIDENCE_THRESHOLD = float(os.getenv("YOLO_CONFIDENCE_THRESHOLD", "0.5"))

# === Helper Functions ===

def get_zone_for_drone(drone_id: str) -> Zone:
    """Get the zone assigned to a drone agent."""
    for zone in ZONES.values():
        if zone.assigned_drone == drone_id:
            return zone
    raise ValueError(f"No zone assigned to drone: {drone_id}")


def get_drone_for_zone(zone_name: str) -> str:
    """Get the drone agent ID assigned to a zone."""
    zone = ZONES.get(zone_name.upper())
    if zone is None:
        raise ValueError(f"Unknown zone: {zone_name}")
    return zone.assigned_drone


def get_px4_config(drone_id: str) -> dict:
    """Get PX4 instance configuration for a drone."""
    config = PX4_INSTANCES.get(drone_id)
    if config is None:
        raise ValueError(f"No PX4 config for drone: {drone_id}")
    return config
