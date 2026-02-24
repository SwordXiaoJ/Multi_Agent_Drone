from typing import List, Dict, Optional, Any
from pydantic import BaseModel, Field
from datetime import datetime
from enum import Enum


class VerificationStatus(str, Enum):
    """Verification status"""
    PASS = "PASS"
    FAIL = "FAIL"
    INCONCLUSIVE = "INCONCLUSIVE"


class VerificationTestResult(str, Enum):
    """Individual test result"""
    PASS = "pass"
    FAIL = "fail"
    SKIP = "skip"


class VerificationTest(BaseModel):
    """Single verification test result"""
    test_name: str
    result: VerificationTestResult
    details: Dict[str, Any] = Field(default_factory=dict)


class VerificationRecommendation(str, Enum):
    """Recommended action after verification"""
    ACCEPT = "accept"
    REPLAN_MULTI = "replan_multi"
    REPLAN_DIFFERENT_DRONES = "replan_different_drones"
    HUMAN_REVIEW = "human_review"
    ABORT = "abort"


class VerificationReport(BaseModel):
    """Verification report for search results"""
    request_id: str
    status: VerificationStatus
    tests_performed: List[VerificationTest]
    primary_result: Optional[Dict[str, Any]] = None
    multi_drone_results: Optional[List[Dict[str, Any]]] = None
    recommendation: VerificationRecommendation
    notes: str = ""
    timestamp: datetime = Field(default_factory=datetime.utcnow)


class VerificationConfig(BaseModel):
    """Configuration for verification"""
    confidence_threshold: float = Field(0.5, ge=0, le=1)
    require_snapshot: bool = False
    min_area_coverage_pct: float = Field(50.0, ge=0, le=100)
