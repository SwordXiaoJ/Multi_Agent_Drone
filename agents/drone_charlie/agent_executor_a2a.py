"""
Agent Executor for Drone Search Agent (A2A SDK).
Same pattern as the existing medical agent executor.
"""

import json
import logging
from uuid import uuid4

from a2a.server.agent_execution import AgentExecutor, RequestContext
from a2a.server.events import EventQueue
from a2a.types import (
    UnsupportedOperationError, JSONRPCResponse,
    ContentTypeNotSupportedError, InternalError,
    Message, Role, Part, TextPart,
)
from a2a.utils import new_task
from a2a.utils.errors import ServerError

from agents.drone_charlie.agent import DroneSearchAgent
from agents.drone_charlie.card import AGENT_CARD, AGENT_ID
from config.drone_config import get_zone_for_drone, get_px4_config

logger = logging.getLogger("drone_charlie.agent_executor")


class DroneAgentExecutor(AgentExecutor):
    """A2A Agent Executor for Drone Charlie."""

    def __init__(self):
        zone = get_zone_for_drone(AGENT_ID)
        px4_config = get_px4_config(AGENT_ID)
        self.agent = DroneSearchAgent(AGENT_ID, zone, px4_config)
        self.agent_card = AGENT_CARD.model_dump(mode="json", exclude_none=True)
        logger.info(f"Initialized DroneAgentExecutor: {AGENT_ID}")

    def _validate_request(self, context: RequestContext) -> JSONRPCResponse | None:
        if not context or not context.message or not context.message.parts:
            return JSONRPCResponse(error=ContentTypeNotSupportedError())
        return None

    async def execute(self, context: RequestContext, event_queue: EventQueue) -> None:
        validation_error = self._validate_request(context)
        if validation_error:
            await event_queue.enqueue_event(validation_error)
            return

        prompt = context.get_user_input()
        task = context.current_task
        if not task:
            task = new_task(context.message)
            await event_queue.enqueue_event(task)

        try:
            request = self._parse_request(context.message, prompt)
            result = await self.agent.search(request)
            output = self._format_output(result)

            message = Message(
                message_id=str(uuid4()),
                role=Role.agent,
                metadata={"name": self.agent_card["name"]},
                parts=[Part(TextPart(text=output))],
            )
            await event_queue.enqueue_event(message)

        except Exception as e:
            logger.error(f"Error processing search: {e}")
            raise ServerError(error=InternalError()) from e

    async def cancel(self, request: RequestContext, event_queue: EventQueue) -> None:
        raise ServerError(error=UnsupportedOperationError())

    def _parse_request(self, message: Message, prompt: str) -> dict:
        target_type = "any"
        request = {
            "request_id": message.message_id,
            "prompt": prompt,
            "target_type": target_type,
        }

        # Try to parse structured payload from message
        if message.metadata:
            if "target_type" in message.metadata:
                request["target_type"] = message.metadata["target_type"]
            if "search_pattern" in message.metadata:
                request["search_pattern"] = message.metadata["search_pattern"]

        # Also try to parse from message text (planner sends JSON payload)
        try:
            if "\nTask: " in prompt:
                _, payload_str = prompt.split("\nTask: ", 1)
                payload = json.loads(payload_str)
                if "target_type" in payload:
                    request["target_type"] = payload["target_type"]
                if "prompt" in payload:
                    request["prompt"] = payload["prompt"]
        except (json.JSONDecodeError, ValueError):
            pass

        return request

    def _format_output(self, result) -> str:
        output = f"Search Result:\n"
        output += f"Agent: {result.agent_id}\n"
        output += f"Detections: {len(result.detections)}\n"
        output += f"Area Covered: {result.area_covered_pct:.1f}%\n"
        output += f"Mission Time: {result.mission_time_ms}ms\n"
        output += f"Pattern: {result.search_pattern}\n"
        output += f"Waypoints: {result.waypoints_completed}/{result.waypoints_total}\n"
        output += f"Battery: {result.drone_battery_pct:.0f}%\n"

        if result.detections:
            output += f"\nDetections:\n"
            for i, det in enumerate(result.detections):
                output += f"  {i+1}. {det.label} ({det.confidence:.2f}) at ({det.gps_lat:.6f}, {det.gps_lon:.6f})\n"

        return output
