"""
Drone search agent using LangGraph workflow.

Workflow: START -> plan_mission -> execute_mission -> analyze_results -> finalize -> END
"""

import time
import logging
import os
from typing import Dict, Any, Optional, List, TypedDict, Annotated
from datetime import datetime

from langgraph.graph import StateGraph, START, END
from langgraph.graph.message import add_messages
from langchain_core.messages import HumanMessage, AIMessage

from shared.schemas.detection import Detection
from shared.schemas.result import SearchResult
from shared.schemas.mission import MissionPlan
from shared.schemas.zone import Zone
from agents.common.search_patterns import generate_search_pattern
from agents.common.mission_executor import MissionExecutor

try:
    from ioa_observe.sdk.decorators import agent as observe_agent, graph as observe_graph
    _observe_available = True
except ImportError:
    def observe_agent(*args, **kwargs):
        return args[0] if args and callable(args[0]) else lambda f: f
    def observe_graph(*args, **kwargs):
        return args[0] if args and callable(args[0]) else lambda f: f
    _observe_available = False

logger = logging.getLogger(__name__)


class DroneSearchState(TypedDict):
    """State maintained throughout the search workflow."""
    request_id: str
    prompt: str
    target_type: str
    zone: Optional[Dict[str, Any]]
    mission_plan: Optional[Dict[str, Any]]
    detections: List[Dict[str, Any]]
    mission_status: str
    area_covered_pct: float
    mission_time_ms: int
    waypoints_completed: int
    waypoints_total: int
    drone_battery_pct: float
    search_pattern: str
    error: str
    messages: Annotated[list, add_messages]


class DroneSearchAgent:
    """
    Drone search agent for a specific zone.

    Uses LangGraph workflow: plan -> execute -> analyze -> finalize.
    """

    def __init__(self, agent_id: str, zone: Zone, px4_config: dict):
        self.agent_id = agent_id
        self.zone = zone
        self.px4_config = px4_config

        self.executor = MissionExecutor(
            drone_id=agent_id,
            system_address=px4_config["system_address"],
            camera_topic=px4_config["camera_topic"],
            yolo_model=os.getenv("YOLO_MODEL", "yolov8n.pt"),
            yolo_confidence=float(os.getenv("YOLO_CONFIDENCE_THRESHOLD", "0.5")),
        )

        self.graph = self._build_graph()
        logger.info(f"DroneSearchAgent initialized: {agent_id}, zone={zone.name}")

    @observe_graph(name="drone_search_graph", description="Drone search workflow: plan -> execute -> analyze -> finalize")
    def _build_graph(self) -> StateGraph:
        workflow = StateGraph(DroneSearchState)

        workflow.add_node("plan_mission", self._plan_mission_node)
        workflow.add_node("execute_mission", self._execute_mission_node)
        workflow.add_node("analyze_results", self._analyze_results_node)
        workflow.add_node("finalize", self._finalize_node)

        workflow.add_edge(START, "plan_mission")
        workflow.add_edge("plan_mission", "execute_mission")
        workflow.add_edge("execute_mission", "analyze_results")
        workflow.add_edge("analyze_results", "finalize")
        workflow.add_edge("finalize", END)

        return workflow.compile()

    async def _plan_mission_node(self, state: DroneSearchState) -> dict:
        """Generate mission plan with waypoints."""
        pattern = state.get("search_pattern", os.getenv("DEFAULT_SEARCH_PATTERN", "lawnmower"))
        altitude = float(os.getenv("DEFAULT_SEARCH_ALTITUDE_M", "20.0"))
        speed = float(os.getenv("DEFAULT_SEARCH_SPEED_MS", "5.0"))

        waypoints = generate_search_pattern(
            pattern_name=pattern,
            zone=self.zone,
            altitude_m=altitude,
        )

        mission = MissionPlan(
            drone_id=self.agent_id,
            zone=self.zone,
            target_type=state.get("target_type", "any"),
            search_pattern=pattern,
            altitude_m=altitude,
            speed_m_s=speed,
            waypoints=waypoints,
        )

        return {
            "mission_plan": mission.model_dump(),
            "waypoints_total": len(waypoints),
            "messages": [AIMessage(content=f"Mission planned: {pattern} pattern, {len(waypoints)} waypoints, {altitude}m altitude")],
        }

    async def _execute_mission_node(self, state: DroneSearchState) -> dict:
        """Execute the search mission using MissionExecutor."""
        mission_data = state["mission_plan"]
        mission = MissionPlan(**mission_data)
        target_type = state.get("target_type", "any")

        try:
            result = await self.executor.execute(
                mission=mission,
                target_type=target_type,
                stop_on_first=False,
            )

            return {
                "detections": [d.model_dump() for d in result.detections],
                "area_covered_pct": result.area_covered_pct,
                "mission_time_ms": result.mission_time_ms,
                "waypoints_completed": result.waypoints_completed,
                "drone_battery_pct": result.drone_battery_pct,
                "mission_status": "completed",
                "messages": [AIMessage(content=f"Mission completed: {len(result.detections)} detections, {result.area_covered_pct:.0f}% covered")],
            }
        except Exception as e:
            logger.error(f"[{self.agent_id}] Mission execution failed: {e}")
            return {
                "detections": [],
                "mission_status": "failed",
                "error": str(e),
                "messages": [AIMessage(content=f"Mission failed: {e}")],
            }

    async def _analyze_results_node(self, state: DroneSearchState) -> dict:
        """Analyze detection results."""
        detections = state.get("detections", [])
        target_type = state.get("target_type", "any")

        if detections:
            best = max(detections, key=lambda d: d["confidence"])
            msg = f"Analysis: {len(detections)} objects found. Best: {best['label']} ({best['confidence']:.2f}) at ({best['gps_lat']:.6f}, {best['gps_lon']:.6f})"
        else:
            msg = f"Analysis: No {target_type} objects detected in zone {self.zone.name}"

        return {
            "messages": [AIMessage(content=msg)],
        }

    async def _finalize_node(self, state: DroneSearchState) -> dict:
        """Finalize the search result."""
        return {
            "messages": [AIMessage(content=f"Search finalized: {state.get('mission_status', 'unknown')}")],
        }

    @observe_agent(name="drone_search", description="Drone aerial search agent", protocol="A2A")
    async def search(self, request: Dict[str, Any]) -> SearchResult:
        """Main entry point -- runs the LangGraph search workflow."""
        request_id = request.get("request_id", f"req-{datetime.utcnow().timestamp()}")
        prompt = request.get("prompt", "Search this zone")
        target_type = request.get("target_type", "any")

        initial_state: DroneSearchState = {
            "request_id": request_id,
            "prompt": prompt,
            "target_type": target_type,
            "zone": self.zone.model_dump(),
            "mission_plan": None,
            "detections": [],
            "mission_status": "pending",
            "area_covered_pct": 0.0,
            "mission_time_ms": 0,
            "waypoints_completed": 0,
            "waypoints_total": 0,
            "drone_battery_pct": 100.0,
            "search_pattern": request.get("search_pattern", os.getenv("DEFAULT_SEARCH_PATTERN", "lawnmower")),
            "error": "",
            "messages": [HumanMessage(content=prompt)],
        }

        final_state = await self.graph.ainvoke(initial_state)

        detections = [Detection(**d) for d in final_state.get("detections", [])]

        return SearchResult(
            request_id=request_id,
            agent_id=self.agent_id,
            detections=detections,
            area_covered_pct=final_state.get("area_covered_pct", 0.0),
            mission_time_ms=final_state.get("mission_time_ms", 0),
            search_pattern=final_state.get("search_pattern", "lawnmower"),
            waypoints_completed=final_state.get("waypoints_completed", 0),
            waypoints_total=final_state.get("waypoints_total", 0),
            drone_battery_pct=final_state.get("drone_battery_pct", 0.0),
        )
