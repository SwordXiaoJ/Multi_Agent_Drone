from typing import List, Dict, Optional, Any
from pydantic import BaseModel, Field
from datetime import datetime


class AgentSkillSchema(BaseModel):
    """Output schema for agent skill"""
    type: str
    properties: Dict[str, Any]


class AgentSkill(BaseModel):
    """Agent skill definition"""
    id: str
    name: str
    description: str
    tags: List[str] = Field(default_factory=list)
    input_modes: List[str] = Field(default_factory=list)
    output_schema: Optional[AgentSkillSchema] = None


class AgentPerformanceMetrics(BaseModel):
    """Performance metrics for agent"""
    avg_latency_ms: float
    p95_latency_ms: float
    success_rate: float = Field(..., ge=0, le=1)
    throughput_rps: float


class AgentConstraints(BaseModel):
    """Agent constraints and capabilities"""
    max_search_radius_m: float = 500.0
    max_altitude_m: float = 50.0
    supported_patterns: List[str] = Field(default_factory=lambda: ["lawnmower", "spiral", "expanding_square"])


class AgentCapabilities(BaseModel):
    """Agent capabilities"""
    skills: List[AgentSkill]


class AgentRecord(BaseModel):
    """Agent record for discovery"""
    agent_id: str
    name: str = Field("", description="Agent display name")
    description: str = Field("", description="Agent description for LLM-based selection")
    organization: str
    url: str = Field(..., description="Agent endpoint URL")
    capabilities: AgentCapabilities
    performance_metrics: Optional[AgentPerformanceMetrics] = None
    constraints: AgentConstraints = Field(default_factory=AgentConstraints)
    last_heartbeat: datetime = Field(default_factory=datetime.utcnow)
    ttl_seconds: int = 60


class DiscoveryQuery(BaseModel):
    """Query for agent discovery"""
    skill_id: Optional[str] = None
    tags: List[str] = Field(default_factory=list)
    min_success_rate: float = Field(0.0, ge=0, le=1)
    max_latency_ms: Optional[int] = None
    limit: int = Field(10, ge=1, le=100)
    organization: Optional[str] = None
