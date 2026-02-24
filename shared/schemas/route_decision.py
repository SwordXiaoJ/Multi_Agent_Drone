from typing import List, Dict, Optional, Any
from pydantic import BaseModel, Field
from datetime import datetime
from enum import Enum


class AgentRole(str, Enum):
    """Role of drone agent in execution"""
    PRIMARY = "primary"
    SECONDARY = "secondary"
    ENSEMBLE = "ensemble"


class SelectedAgent(BaseModel):
    """Drone agent selected for search task"""
    agent_id: str
    name: str = Field("", description="Agent display name for A2A topic routing")
    url: str
    role: AgentRole
    selection_score: float
    selection_reason: str


class ExecutionStrategy(str, Enum):
    """Strategy for task execution"""
    SINGLE_DRONE = "single_drone"
    MULTI_DRONE = "multi_drone"
    SEQUENTIAL_FALLBACK = "sequential_fallback"


class FallbackAction(str, Enum):
    """Action to take on failure"""
    REPLAN_MULTI = "replan_multi"
    TRY_SECONDARY = "try_secondary"
    HUMAN_REVIEW = "human_review"
    ABORT = "abort"


class FallbackPolicy(BaseModel):
    """Policy for handling failures"""
    on_no_detection: FallbackAction = FallbackAction.REPLAN_MULTI
    on_drone_failure: FallbackAction = FallbackAction.TRY_SECONDARY
    on_low_confidence: FallbackAction = FallbackAction.REPLAN_MULTI


class RouteDecision(BaseModel):
    """Plan for routing search task to drone agents"""
    request_id: str
    selected_agents: List[SelectedAgent]
    strategy: ExecutionStrategy
    fallback_policy: FallbackPolicy = Field(default_factory=FallbackPolicy)
    created_at: datetime = Field(default_factory=datetime.utcnow)
