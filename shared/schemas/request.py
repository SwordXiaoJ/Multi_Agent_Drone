from typing import Optional, List
from pydantic import BaseModel, Field


class SearchConstraints(BaseModel):
    """Constraints for search task"""
    timeout_ms: int = Field(60000, description="Task timeout in milliseconds")
    min_confidence: float = Field(0.5, ge=0, le=1, description="Minimum detection confidence")
    max_altitude_m: float = Field(50.0, description="Maximum flight altitude")
    require_verification: bool = Field(True, description="Whether to verify results")
    preferred_zones: Optional[List[str]] = Field(None, description="Preferred zones to search")


class SearchMetadata(BaseModel):
    """Metadata for search request"""
    user_id: Optional[str] = None
    session_id: Optional[str] = None
    tags: Optional[List[str]] = None


class SearchRequest(BaseModel):
    """Complete search request"""
    request_id: str = Field(..., description="Unique request identifier")
    prompt: str = Field(..., description="Natural language search command")
    target_type: Optional[str] = Field(None, description="Parsed target type: tank, vehicle, person")
    area: Optional[str] = Field(None, description="Parsed area: A, B, C, or 'all'")
    constraints: SearchConstraints = Field(default_factory=SearchConstraints)
    metadata: Optional[SearchMetadata] = None

    class Config:
        json_schema_extra = {
            "example": {
                "request_id": "req-20260223-103045-abc",
                "prompt": "Find a tank in area A",
                "target_type": "tank",
                "area": "A",
                "constraints": {
                    "timeout_ms": 60000,
                    "min_confidence": 0.5
                }
            }
        }
