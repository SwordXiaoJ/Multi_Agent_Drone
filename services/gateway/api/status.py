"""Status API endpoints for frontend dashboard."""

import logging
from typing import List, Dict, Any, Optional
from datetime import datetime
from fastapi import APIRouter
from pydantic import BaseModel

logger = logging.getLogger(__name__)

router = APIRouter()


class DroneStatus(BaseModel):
    """Single drone status."""
    drone_id: str
    name: str
    zone: str
    status: str  # "idle", "flying", "searching", "landing", "offline"
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    altitude: Optional[float] = None
    battery: Optional[float] = None
    last_update: str


class Detection(BaseModel):
    """Single object detection."""
    id: str
    drone_id: str
    object_type: str
    confidence: float
    latitude: float
    longitude: float
    timestamp: str
    zone: str


class SystemStatus(BaseModel):
    """Overall system status."""
    total_drones: int
    active_drones: int
    total_detections: int
    mission_status: str  # "idle", "active", "completed"
    uptime_seconds: float


# Import zone configuration for default positions
try:
    from config.drone_config import ZONES as ZONE_CONFIG
    ZONE_CENTERS = {
        "A": (ZONE_CONFIG["A"].center_lat, ZONE_CONFIG["A"].center_lon),
        "B": (ZONE_CONFIG["B"].center_lat, ZONE_CONFIG["B"].center_lon),
        "C": (ZONE_CONFIG["C"].center_lat, ZONE_CONFIG["C"].center_lon),
    }
except ImportError:
    # Fallback coordinates
    ZONE_CENTERS = {
        "A": (47.39860, 8.5456),
        "B": (47.39770, 8.5456),
        "C": (47.39680, 8.5456),
    }

# In-memory storage (will be replaced with shared state management)
_drone_statuses: Dict[str, DroneStatus] = {
    "drone-alpha-search-001": DroneStatus(
        drone_id="drone-alpha-search-001",
        name="Alpha",
        zone="A",
        status="idle",
        latitude=ZONE_CENTERS["A"][0],
        longitude=ZONE_CENTERS["A"][1],
        altitude=0.0,
        battery=100.0,
        last_update=datetime.now().isoformat(),
    ),
    "drone-bravo-search-001": DroneStatus(
        drone_id="drone-bravo-search-001",
        name="Bravo",
        zone="B",
        status="idle",
        latitude=ZONE_CENTERS["B"][0],
        longitude=ZONE_CENTERS["B"][1],
        altitude=0.0,
        battery=100.0,
        last_update=datetime.now().isoformat(),
    ),
    "drone-charlie-search-001": DroneStatus(
        drone_id="drone-charlie-search-001",
        name="Charlie",
        zone="C",
        status="idle",
        latitude=ZONE_CENTERS["C"][0],
        longitude=ZONE_CENTERS["C"][1],
        altitude=0.0,
        battery=100.0,
        last_update=datetime.now().isoformat(),
    ),
}

_detections: List[Detection] = []
_system_start_time = datetime.now()


@router.get("/api/drones/status", response_model=List[DroneStatus])
async def get_drones_status():
    """Get status of all drones."""
    return list(_drone_statuses.values())


@router.get("/api/drones/{drone_id}/status", response_model=DroneStatus)
async def get_drone_status(drone_id: str):
    """Get status of a specific drone."""
    if drone_id not in _drone_statuses:
        return DroneStatus(
            drone_id=drone_id,
            name=drone_id.split("-")[1].title() if "-" in drone_id else "Unknown",
            zone="Unknown",
            status="offline",
            last_update=datetime.now().isoformat(),
        )
    return _drone_statuses[drone_id]


@router.get("/api/detections", response_model=List[Detection])
async def get_detections(limit: int = 100):
    """Get all detections (most recent first)."""
    return sorted(_detections, key=lambda x: x.timestamp, reverse=True)[:limit]


@router.get("/api/detections/{zone}", response_model=List[Detection])
async def get_detections_by_zone(zone: str, limit: int = 100):
    """Get detections for a specific zone."""
    zone_detections = [d for d in _detections if d.zone.upper() == zone.upper()]
    return sorted(zone_detections, key=lambda x: x.timestamp, reverse=True)[:limit]


@router.get("/api/system/status", response_model=SystemStatus)
async def get_system_status():
    """Get overall system status."""
    active_count = sum(1 for d in _drone_statuses.values() if d.status != "offline")
    uptime = (datetime.now() - _system_start_time).total_seconds()

    # Determine mission status
    mission_status = "idle"
    if any(d.status in ["flying", "searching"] for d in _drone_statuses.values()):
        mission_status = "active"

    return SystemStatus(
        total_drones=len(_drone_statuses),
        active_drones=active_count,
        total_detections=len(_detections),
        mission_status=mission_status,
        uptime_seconds=uptime,
    )


# === POST endpoints for agents to update status ===

class DroneStatusUpdate(BaseModel):
    """Drone status update from agents."""
    drone_id: str
    status: Optional[str] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    altitude: Optional[float] = None
    battery: Optional[float] = None


class DetectionReport(BaseModel):
    """Detection report from agents."""
    drone_id: str
    object_type: str
    confidence: float
    latitude: float
    longitude: float
    zone: str


@router.post("/api/drones/update")
async def update_drone_status_api(update: DroneStatusUpdate):
    """Receive drone status update from agents (real-time)."""
    update_data = update.model_dump(exclude_none=True, exclude={'drone_id'})
    update_drone_status(update.drone_id, **update_data)
    return {"status": "ok", "drone_id": update.drone_id}


@router.post("/api/detections/report")
async def report_detection_api(detection: DetectionReport):
    """Receive detection report from agents (real-time)."""
    add_detection(
        drone_id=detection.drone_id,
        object_type=detection.object_type,
        confidence=detection.confidence,
        latitude=detection.latitude,
        longitude=detection.longitude,
        zone=detection.zone,
    )
    return {"status": "ok", "detection_id": f"{detection.drone_id}_{len(_detections)}"}


# Internal update functions (can also be called directly)
def update_drone_status(drone_id: str, **kwargs):
    """Update drone status (called internally by agents)."""
    if drone_id not in _drone_statuses:
        _drone_statuses[drone_id] = DroneStatus(
            drone_id=drone_id,
            name=drone_id.split("-")[1].title() if "-" in drone_id else "Unknown",
            zone="Unknown",
            status="offline",
            last_update=datetime.now().isoformat(),
        )

    for key, value in kwargs.items():
        if hasattr(_drone_statuses[drone_id], key):
            setattr(_drone_statuses[drone_id], key, value)

    _drone_statuses[drone_id].last_update = datetime.now().isoformat()
    logger.info(f"Updated drone status: {drone_id} -> {kwargs}")


def add_detection(drone_id: str, object_type: str, confidence: float,
                  latitude: float, longitude: float, zone: str):
    """Add a new detection (called internally by agents)."""
    detection = Detection(
        id=f"{drone_id}_{len(_detections)}",
        drone_id=drone_id,
        object_type=object_type,
        confidence=confidence,
        latitude=latitude,
        longitude=longitude,
        timestamp=datetime.now().isoformat(),
        zone=zone,
    )
    _detections.append(detection)
    logger.info(f"New detection: {object_type} by {drone_id} at ({latitude}, {longitude})")


def clear_detections():
    """Clear all detections."""
    global _detections
    _detections = []
    logger.info("Cleared all detections")