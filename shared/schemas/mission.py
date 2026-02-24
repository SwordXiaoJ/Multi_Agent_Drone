from typing import List, Tuple, Optional
from pydantic import BaseModel, Field
from shared.schemas.zone import Zone


class MissionPlan(BaseModel):
    """Mission plan for a drone search operation"""
    drone_id: str = Field(..., description="Target drone agent ID")
    zone: Zone = Field(..., description="Zone to search")
    target_type: str = Field("any", description="Target object to search for")
    search_pattern: str = Field("lawnmower", description="Search pattern: lawnmower, spiral, expanding_square")
    altitude_m: float = Field(20.0, description="Flight altitude in meters")
    speed_m_s: float = Field(5.0, description="Flight speed in meters per second")
    waypoints: List[Tuple[float, float, float]] = Field(default_factory=list, description="List of (lat, lon, alt) waypoints")
