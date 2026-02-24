#!/usr/bin/env python3
"""
LangGraph-based Planner Agent for Drone Search Missions.

8-node workflow:
1. supervisor       - Parse NL command, extract target + area
2. discover_drones  - Find available drone agents
3. route_decision   - Match area to correct drone(s)
4. plan_missions    - Generate mission plans
5. execute_tasks    - Send missions via A2A
6. reflection       - Evaluate results
7. check_status     - PASS/FAIL/replan
8. finalize         - Format response
"""

import os
import logging
from typing import Dict, Any, List, TypedDict, Annotated, Literal
from datetime import datetime
from uuid import uuid4

from pydantic import BaseModel, Field
from langgraph.graph import StateGraph, START, END
from langgraph.graph.message import add_messages
from langchain_core.messages import HumanMessage, AIMessage, SystemMessage

from a2a.types import AgentCard, AgentCapabilities, AgentSkill

from shared.schemas import (
    SearchRequest, SearchResult,
    RouteDecision, SelectedAgent, ExecutionStrategy, AgentRole,
    DiscoveryQuery, VerificationStatus, AgentRecord
)
from shared.discovery import AgentDiscovery
from services.verifier.main import Verifier
from services.planner.tools import send_message_to_agent, broadcast_message_to_agents, A2AAgentError
from config.llm_config import create_llm, LLM_MODEL
from config.drone_config import ZONES, get_drone_for_zone

try:
    from ioa_observe.sdk.decorators import workflow, graph
    _observe_available = True
except ImportError:
    def workflow(*args, **kwargs):
        return args[0] if args and callable(args[0]) else lambda f: f
    def graph(*args, **kwargs):
        return args[0] if args and callable(args[0]) else lambda f: f
    _observe_available = False

logger = logging.getLogger(__name__)

MAX_REPLANS = 3


# ========== LLM Structured Outputs ==========

class CommandParse(BaseModel):
    """Parsed natural language search command."""
    target_type: str = Field(description="Object to search for: tank, vehicle, person, or 'any'")
    area: str = Field(description="Zone to search: A, B, C, or 'all'")
    is_search_command: bool = Field(description="True if this is a valid search/find command")
    reason: str = Field(description="Brief explanation")


class DroneSelection(BaseModel):
    """Structured output for drone selection."""
    selected_drone_ids: List[str] = Field(description="List of drone agent_ids to dispatch")
    reasoning: str = Field(description="Why these drones were selected")


class ShouldContinue(BaseModel):
    """Structured output for reflection decision."""
    should_continue: bool = Field(description="Whether to continue (replan) or stop")
    reason: str = Field(description="Reason for the decision")


# ========== State Schema ==========

class PlannerState(TypedDict):
    request: SearchRequest
    request_id: str
    iteration: int
    start_time: float
    intent: Dict[str, Any]
    discovered_agents: List[AgentRecord]
    route_decision: RouteDecision
    results: List[Dict[str, Any]]
    verification_status: str
    verification_report: Dict[str, Any]
    final_response: Dict[str, Any]
    messages: Annotated[list, add_messages]
    error: str


class LangGraphPlannerAgent:
    """
    LangGraph-based Planner for drone search missions.

    Workflow: supervisor -> discover -> route -> plan -> execute -> reflect -> check -> finalize
    """

    def __init__(self, discovery: AgentDiscovery):
        self.discovery = discovery
        self.verifier = Verifier()

        try:
            self.llm = create_llm()
            logger.info(f"LLM initialized: {LLM_MODEL}")
        except Exception as e:
            logger.error(f"Failed to initialize LLM: {e}")
            self.llm = None

        self.graph = self._build_graph()
        logger.info("LangGraph Planner initialized for drone search")

    @graph(name="planner_graph", description="Drone search planning workflow")
    def _build_graph(self) -> StateGraph:
        workflow = StateGraph(PlannerState)

        workflow.add_node("supervisor", self._supervisor_node)
        workflow.add_node("discover_drones", self._discover_drones_node)
        workflow.add_node("route_decision", self._route_decision_node)
        workflow.add_node("execute_tasks", self._execute_tasks_node)
        workflow.add_node("reflection", self._reflection_node)
        workflow.add_node("check_status", self._check_status_node)
        workflow.add_node("finalize_response", self._finalize_response_node)
        workflow.add_node("handle_error", self._handle_error_node)

        workflow.add_edge(START, "supervisor")
        workflow.add_conditional_edges(
            "supervisor",
            self._after_supervisor,
            {"continue": "discover_drones", "rejected": "handle_error"}
        )
        workflow.add_edge("discover_drones", "route_decision")
        workflow.add_conditional_edges(
            "route_decision",
            self._should_use_multi_drone,
            {"single": "execute_tasks", "multi": "execute_tasks", "error": "handle_error"}
        )
        workflow.add_edge("execute_tasks", "reflection")
        workflow.add_edge("reflection", "check_status")
        workflow.add_conditional_edges(
            "check_status",
            self._decide_next_action,
            {"success": "finalize_response", "replan": "supervisor", "max_replans": "finalize_response", "error": "handle_error"}
        )
        workflow.add_edge("finalize_response", END)
        workflow.add_edge("handle_error", END)

        return workflow.compile()

    # ========== Node Implementations ==========

    async def _supervisor_node(self, state: PlannerState) -> PlannerState:
        """Parse NL command and extract target type + area."""
        request = state["request"]
        prompt = request.prompt

        if self.llm and state["iteration"] == 1:
            try:
                parse_llm = create_llm().with_structured_output(CommandParse, strict=True)
                sys_msg = SystemMessage(content="""You are a command parser for a drone aerial search system.

Parse the user's natural language command to extract:
- target_type: what to search for (tank, vehicle, person, aircraft, boat, or 'any')
- area: which zone to search (A, B, C, or 'all' for all zones)
- is_search_command: whether this is a valid search/find/locate command

Zone descriptions:
- Zone A: Northern sector, open terrain
- Zone B: Central sector, mixed terrain
- Zone C: Southern sector, forested area

ACCEPT: "find a tank in area A", "search zone B for vehicles", "locate personnel in the southern sector"
REJECT: "what's the weather?", "tell me a joke" """)

                result = await parse_llm.ainvoke([sys_msg, HumanMessage(content=f"User command: {prompt}")])

                if not result.is_search_command:
                    state["error"] = f"NOT_SEARCH: {result.reason}"
                    return state

                state["intent"] = {
                    "target_type": result.target_type,
                    "area": result.area,
                    "reasoning": result.reason,
                }
                # Update request with parsed fields
                state["request"] = SearchRequest(
                    request_id=request.request_id,
                    prompt=request.prompt,
                    target_type=result.target_type,
                    area=result.area,
                    constraints=request.constraints,
                    metadata=request.metadata,
                )
                state["messages"].append(AIMessage(content=f"Parsed: target={result.target_type}, area={result.area}"))

            except Exception as e:
                logger.warning(f"LLM parsing failed, using fallback: {e}")
                state["intent"] = self._fallback_parse(prompt)
        else:
            state["intent"] = self._fallback_parse(prompt)

        return state

    def _fallback_parse(self, prompt: str) -> Dict[str, Any]:
        """Keyword-based command parsing fallback."""
        p = prompt.lower()
        target = "any"
        area = "all"

        for t in ["tank", "vehicle", "car", "truck", "person", "personnel", "aircraft", "boat"]:
            if t in p:
                target = t if t not in ("car", "truck", "personnel") else {"car": "vehicle", "truck": "vehicle", "personnel": "person"}[t]
                break

        for z in ["a", "b", "c"]:
            if f"zone {z}" in p or f"area {z}" in p or f"sector {z}" in p:
                area = z.upper()
                break
        if "northern" in p:
            area = "A"
        elif "central" in p:
            area = "B"
        elif "southern" in p:
            area = "C"
        elif "all" in p:
            area = "all"

        return {"target_type": target, "area": area, "reasoning": "Keyword match fallback"}

    async def _discover_drones_node(self, state: PlannerState) -> PlannerState:
        """Discover available drone agents."""
        import asyncio
        try:
            all_agents = await asyncio.wait_for(self.discovery.discover_all(limit=10), timeout=5.0)
            state["discovered_agents"] = all_agents
            state["messages"].append(AIMessage(content=f"Discovered {len(all_agents)} drone agents"))
        except Exception as e:
            logger.error(f"Discovery failed: {e}")
            state["discovered_agents"] = []
            state["error"] = "NO_DRONES_AVAILABLE"
        return state

    def _route_decision_node(self, state: PlannerState) -> PlannerState:
        """Route to correct drone(s) based on area."""
        intent = state.get("intent", {})
        area = intent.get("area", "all")
        agents = state.get("discovered_agents", [])

        selected = []
        if area.upper() == "ALL":
            for i, agent in enumerate(agents):
                selected.append(SelectedAgent(
                    agent_id=agent.agent_id, name=agent.name, url=agent.url,
                    role=AgentRole.ENSEMBLE, selection_score=0.9, selection_reason=f"All-zone search"
                ))
        else:
            try:
                target_drone_id = get_drone_for_zone(area)
                for agent in agents:
                    if agent.agent_id == target_drone_id:
                        selected.append(SelectedAgent(
                            agent_id=agent.agent_id, name=agent.name, url=agent.url,
                            role=AgentRole.PRIMARY, selection_score=0.95, selection_reason=f"Assigned to zone {area}"
                        ))
                        break
            except ValueError:
                pass

            if not selected and agents:
                agent = agents[0]
                selected.append(SelectedAgent(
                    agent_id=agent.agent_id, name=agent.name, url=agent.url,
                    role=AgentRole.PRIMARY, selection_score=0.7, selection_reason="Fallback: first available"
                ))

        strategy = ExecutionStrategy.MULTI_DRONE if len(selected) > 1 else ExecutionStrategy.SINGLE_DRONE

        state["route_decision"] = RouteDecision(
            request_id=state["request_id"],
            selected_agents=selected,
            strategy=strategy,
        )
        state["messages"].append(AIMessage(content=f"Route: {len(selected)} drone(s), strategy={strategy.value}"))
        return state

    @staticmethod
    def _make_agent_card(name: str, url: str) -> AgentCard:
        return AgentCard(
            name=name, url=url, version="1.0.0",
            description=f"Drone agent {name}",
            capabilities=AgentCapabilities(streaming=False),
            skills=[AgentSkill(id="aerial_search", name="Aerial Search", description=f"Search by {name}", tags=["search"])],
            defaultInputModes=["text"],
            defaultOutputModes=["text", "application/json"],
        )

    async def _execute_tasks_node(self, state: PlannerState) -> PlannerState:
        """Send search missions to drone agents via A2A."""
        request = state["request"]
        route = state["route_decision"]
        intent = state.get("intent", {})

        task_payload = {
            "request_id": request.request_id,
            "prompt": request.prompt,
            "target_type": intent.get("target_type", "any"),
        }

        results = []
        try:
            if route.strategy == ExecutionStrategy.SINGLE_DRONE:
                primary = route.selected_agents[0]
                card = self._make_agent_card(primary.name or primary.agent_id, primary.url)
                try:
                    result = await send_message_to_agent(card, request.prompt, task_payload)
                    if result.get("status") == "success":
                        results.append(result)
                except A2AAgentError as e:
                    logger.error(f"Drone failed: {e}")
            else:
                cards = [self._make_agent_card(a.name or a.agent_id, a.url) for a in route.selected_agents]
                batch_results = await broadcast_message_to_agents(cards, request.prompt, task_payload)
                results.extend([r for r in batch_results if r.get("status") == "success"])

            state["results"] = results
            state["messages"].append(AIMessage(content=f"Execution: {len(results)} results via A2A"))
            if not results:
                state["error"] = "ALL_DRONES_FAILED"
        except Exception as e:
            state["error"] = str(e)
            state["results"] = []
        return state

    async def _reflection_node(self, state: PlannerState) -> PlannerState:
        """Evaluate search results."""
        results = state.get("results", [])
        if not results:
            state["verification_status"] = "FAIL"
            return state

        # Check if any detections were found
        has_detections = False
        for r in results:
            response_text = r.get("response", "")
            if "Detections: 0" not in response_text and "Detections:" in response_text:
                has_detections = True
                break

        if has_detections:
            state["verification_status"] = "PASS"
            state["messages"].append(AIMessage(content="Reflection: Target detected"))
        elif state["iteration"] < MAX_REPLANS:
            state["verification_status"] = "FAIL"
            state["messages"].append(AIMessage(content="Reflection: No detections, may replan"))
        else:
            state["verification_status"] = "PASS"
            state["messages"].append(AIMessage(content="Reflection: Max iterations, accepting result"))

        return state

    def _check_status_node(self, state: PlannerState) -> PlannerState:
        status = state.get("verification_status", "FAIL")
        iteration = state["iteration"]
        if status == "PASS":
            state["messages"].append(AIMessage(content="Status: SUCCESS"))
        elif iteration >= MAX_REPLANS:
            state["messages"].append(AIMessage(content="Status: MAX_REPLANS_EXCEEDED"))
        else:
            state["messages"].append(AIMessage(content=f"Status: REPLAN (iteration {iteration + 1})"))
            state["iteration"] = iteration + 1
        return state

    def _finalize_response_node(self, state: PlannerState) -> PlannerState:
        results = state.get("results", [])
        total_latency = (datetime.utcnow().timestamp() - state["start_time"]) * 1000

        response = {
            "status": "COMPLETED" if results else "FAILED",
            "results": results,
            "intent": state.get("intent", {}),
            "iterations": state["iteration"],
            "total_latency_ms": int(total_latency),
            "workflow_messages": [msg.content for msg in state["messages"]],
        }
        state["final_response"] = response
        return state

    def _handle_error_node(self, state: PlannerState) -> PlannerState:
        error = state.get("error", "Unknown")
        if error.startswith("NOT_SEARCH:"):
            reason = error.split(":", 1)[1].strip()
            state["final_response"] = {
                "status": "FAILED",
                "error": "NOT_SEARCH",
                "message": f"This system is for drone search missions only. {reason}",
            }
        else:
            state["final_response"] = {
                "status": "FAILED",
                "error": error,
                "iterations": state["iteration"],
            }
        return state

    # ========== Conditional Edges ==========

    def _after_supervisor(self, state: PlannerState) -> Literal["continue", "rejected"]:
        return "rejected" if state.get("error", "").startswith("NOT_SEARCH") else "continue"

    def _should_use_multi_drone(self, state: PlannerState) -> Literal["single", "multi", "error"]:
        if state.get("error"):
            return "error"
        if not state.get("route_decision") or not state["route_decision"].selected_agents:
            return "error"
        return "multi" if len(state["route_decision"].selected_agents) > 1 else "single"

    def _decide_next_action(self, state: PlannerState) -> Literal["success", "replan", "max_replans", "error"]:
        if state.get("error"):
            return "error"
        status = state.get("verification_status", "FAIL")
        if status == "PASS":
            return "success"
        return "max_replans" if state["iteration"] >= MAX_REPLANS else "replan"

    # ========== Public API ==========

    @workflow(name="plan_and_execute", description="Plan and execute drone search mission")
    async def plan_and_execute(self, request: SearchRequest) -> Dict[str, Any]:
        initial_state: PlannerState = {
            "request": request,
            "request_id": request.request_id,
            "iteration": 1,
            "start_time": datetime.utcnow().timestamp(),
            "intent": {},
            "discovered_agents": [],
            "route_decision": None,
            "results": [],
            "verification_status": "",
            "verification_report": {},
            "final_response": {},
            "messages": [HumanMessage(content=request.prompt)],
            "error": "",
        }

        try:
            final_state = await self.graph.ainvoke(initial_state)
            return final_state["final_response"]
        except Exception as e:
            logger.error(f"Planning error: {e}")
            return {"status": "FAILED", "error": str(e)}
