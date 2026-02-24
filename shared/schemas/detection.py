from typing import Optional, List
from pydantic import BaseModel, Field
from datetime import datetime


class Detection(BaseModel):
    """Single object detection from drone camera"""
    label: str = Field(..., description="Detected object class: tank, vehicle, person, etc.")
    confidence: float = Field(..., ge=0, le=1, description="Detection confidence score")
    gps_lat: float = Field(..., description="GPS latitude of detection")
    gps_lon: float = Field(..., description="GPS longitude of detection")
    altitude: float = Field(..., description="Drone altitude at detection time")
    bbox: Optional[List[float]] = Field(None, description="Bounding box [x1, y1, x2, y2] in image")
    snapshot_base64: Optional[str] = Field(None, description="Base64-encoded snapshot of detection")
    timestamp: datetime = Field(default_factory=datetime.utcnow)
