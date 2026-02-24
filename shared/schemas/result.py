from typing import List, Optional, Dict, Any
from pydantic import BaseModel, Field
from datetime import datetime
from shared.schemas.detection import Detection


class SearchResult(BaseModel):
    """Result from a drone search mission"""
    request_id: str = Field(..., description="Original request ID")
    agent_id: str = Field(..., description="Drone agent ID that executed the search")
    detections: List[Detection] = Field(default_factory=list, description="Detected objects")
    area_covered_pct: float = Field(0.0, ge=0, le=100, description="Percentage of zone searched")
    mission_time_ms: int = Field(0, description="Total mission time in milliseconds")
    search_pattern: str = Field("lawnmower", description="Search pattern used")
    waypoints_completed: int = Field(0, description="Number of waypoints visited")
    waypoints_total: int = Field(0, description="Total waypoints in mission")
    drone_battery_pct: float = Field(100.0, description="Remaining battery percentage")
    timestamp: datetime = Field(default_factory=datetime.utcnow)

    @property
    def target_found(self) -> bool:
        return len(self.detections) > 0

    @property
    def best_detection(self) -> Optional[Detection]:
        if not self.detections:
            return None
        return max(self.detections, key=lambda d: d.confidence)


class SearchResponse(BaseModel):
    """Complete search response returned to the user"""
    status: str = Field(..., description="COMPLETED, FAILED, INCONCLUSIVE")
    results: List[SearchResult] = Field(default_factory=list)
    intent: Dict[str, Any] = Field(default_factory=dict)
    iterations: int = Field(1)
    total_latency_ms: int = Field(0)
    workflow_messages: List[str] = Field(default_factory=list)
    error: Optional[str] = None
    mismatch_warning: Optional[str] = None
