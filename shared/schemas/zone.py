from typing import Optional
from pydantic import BaseModel, Field


class Zone(BaseModel):
    """Geographic zone assigned to a drone agent"""
    name: str = Field(..., description="Zone identifier: A, B, C")
    center_lat: float = Field(..., description="Zone center latitude")
    center_lon: float = Field(..., description="Zone center longitude")
    radius_m: float = Field(200.0, description="Zone radius in meters")
    assigned_drone: str = Field(..., description="Assigned drone agent ID")
    description: str = Field("", description="Human-readable zone description")
