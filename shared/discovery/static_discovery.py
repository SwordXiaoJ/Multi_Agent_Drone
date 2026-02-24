"""
Static agent discovery with hardcoded drone agent list.
"""
from typing import List
from datetime import datetime
from shared.discovery.base import AgentDiscovery
from shared.schemas.agent_record import (
    AgentRecord, AgentCapabilities, AgentSkill,
    AgentPerformanceMetrics, AgentConstraints, DiscoveryQuery
)


class StaticAgentDiscovery(AgentDiscovery):
    """
    Hardcoded drone agent discovery for development and testing.
    """

    def __init__(self):
        self.agents: List[AgentRecord] = []
        self._initialize_agents()

    def _initialize_agents(self):
        """Define the three drone agents."""
        # Drone Alpha - Zone A
        self.agents.append(AgentRecord(
            agent_id="drone-alpha-search-001",
            name="Drone Alpha - Zone A Search Agent",
            description="Aerial search drone covering Zone A (northern sector, open terrain). Equipped with camera and YOLO detection for finding vehicles, tanks, and personnel.",
            organization="drone-fleet",
            url="http://localhost:9001",
            capabilities=AgentCapabilities(
                skills=[AgentSkill(
                    id="aerial_search",
                    name="Aerial Search - Zone A",
                    description="Search zone A for objects using aerial drone with camera",
                    tags=["drone", "search", "zone_a", "aerial", "detection", "surveillance", "northern"],
                    input_modes=["text"]
                )]
            ),
            performance_metrics=AgentPerformanceMetrics(
                avg_latency_ms=30000,
                p95_latency_ms=60000,
                success_rate=0.90,
                throughput_rps=1
            ),
            last_heartbeat=datetime.utcnow(),
            ttl_seconds=3600
        ))

        # Drone Bravo - Zone B
        self.agents.append(AgentRecord(
            agent_id="drone-bravo-search-001",
            name="Drone Bravo - Zone B Search Agent",
            description="Aerial search drone covering Zone B (central sector, mixed terrain). Equipped with camera and YOLO detection for finding vehicles, tanks, and personnel.",
            organization="drone-fleet",
            url="http://localhost:9002",
            capabilities=AgentCapabilities(
                skills=[AgentSkill(
                    id="aerial_search",
                    name="Aerial Search - Zone B",
                    description="Search zone B for objects using aerial drone with camera",
                    tags=["drone", "search", "zone_b", "aerial", "detection", "surveillance", "central"],
                    input_modes=["text"]
                )]
            ),
            performance_metrics=AgentPerformanceMetrics(
                avg_latency_ms=30000,
                p95_latency_ms=60000,
                success_rate=0.88,
                throughput_rps=1
            ),
            last_heartbeat=datetime.utcnow(),
            ttl_seconds=3600
        ))

        # Drone Charlie - Zone C
        self.agents.append(AgentRecord(
            agent_id="drone-charlie-search-001",
            name="Drone Charlie - Zone C Search Agent",
            description="Aerial search drone covering Zone C (southern sector, forested area). Equipped with camera and YOLO detection for finding vehicles, tanks, and personnel.",
            organization="drone-fleet",
            url="http://localhost:9003",
            capabilities=AgentCapabilities(
                skills=[AgentSkill(
                    id="aerial_search",
                    name="Aerial Search - Zone C",
                    description="Search zone C for objects using aerial drone with camera",
                    tags=["drone", "search", "zone_c", "aerial", "detection", "surveillance", "southern"],
                    input_modes=["text"]
                )]
            ),
            performance_metrics=AgentPerformanceMetrics(
                avg_latency_ms=35000,
                p95_latency_ms=70000,
                success_rate=0.85,
                throughput_rps=1
            ),
            last_heartbeat=datetime.utcnow(),
            ttl_seconds=3600
        ))

    async def discover(self, query: DiscoveryQuery) -> List[AgentRecord]:
        """Discover agents by matching tags."""
        candidates = []
        for agent in self.agents:
            agent_tags = set()
            for skill in agent.capabilities.skills:
                if query.skill_id is None or skill.id == query.skill_id:
                    agent_tags.update(skill.tags)

            query_tags = set(query.tags) if query.tags else set()
            if not query_tags:
                tag_match_score = 1.0
            else:
                matching_tags = agent_tags.intersection(query_tags)
                tag_match_score = len(matching_tags) / len(query_tags) if query_tags else 0

            if tag_match_score == 0 and query_tags:
                continue

            success_rate = agent.performance_metrics.success_rate if agent.performance_metrics else 0.5
            avg_latency = agent.performance_metrics.avg_latency_ms if agent.performance_metrics else 30000
            latency_penalty = avg_latency / 30000
            score = tag_match_score * success_rate / max(latency_penalty, 0.1)
            candidates.append((score, agent))

        candidates.sort(key=lambda x: x[0], reverse=True)
        return [agent for _, agent in candidates[:query.limit]]

    async def connect(self):
        pass

    async def close(self):
        pass
