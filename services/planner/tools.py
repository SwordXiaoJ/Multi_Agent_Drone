"""
A2A Communication Tools for Planner.
Same pattern as existing Agentic_Network_Project.
"""

import asyncio
import json
import os
import logging
from typing import Dict, Any, Optional
from uuid import uuid4

from a2a.types import (
    AgentCard, SendMessageRequest, MessageSendParams,
    Message, Part, TextPart, Role,
)
from agntcy_app_sdk.semantic.a2a.protocol import A2AProtocol
from services.planner.shared import get_factory

logger = logging.getLogger("planner.tools")

DEFAULT_MESSAGE_TRANSPORT = os.getenv("DEFAULT_MESSAGE_TRANSPORT", "SLIM")
TRANSPORT_SERVER_ENDPOINT = os.getenv("TRANSPORT_SERVER_ENDPOINT", "http://localhost:46357")

factory = get_factory()

# Per-agent transport cache: SLIM requires dedicated transports to avoid
# concurrent set_route() conflicts on a shared connection.
_agent_transports: Dict[str, Any] = {}


def _get_agent_transport(agent_name: str):
    """Get or create a cached SLIM transport for a specific agent."""
    if agent_name not in _agent_transports:
        _agent_transports[agent_name] = factory.create_transport(
            DEFAULT_MESSAGE_TRANSPORT,
            endpoint=TRANSPORT_SERVER_ENDPOINT,
            name=f"default/default/planner_to_{agent_name.replace(' ', '_').replace('-', '_')}",
        )
    return _agent_transports[agent_name]


class A2AAgentError(Exception):
    """Custom exception for A2A agent communication errors."""
    pass


async def send_message_to_agent(
    agent_card: AgentCard,
    prompt: str,
    task_payload: Optional[Dict[str, Any]] = None
) -> Dict[str, Any]:
    """Send message to a drone agent via A2A protocol."""
    logger.info(f"Sending message to agent: {agent_card.name}")

    try:
        agent_transport = _get_agent_transport(agent_card.name)

        client = await factory.create_client(
            "A2A",
            agent_topic=A2AProtocol.create_agent_topic(agent_card),
            transport=agent_transport,
        )

        message_text = prompt
        if task_payload:
            message_text = f"{prompt}\n\nTask: {json.dumps(task_payload)}"

        message_metadata = {}
        if task_payload:
            if "target_type" in task_payload:
                message_metadata["target_type"] = task_payload["target_type"]
            if "search_pattern" in task_payload:
                message_metadata["search_pattern"] = task_payload["search_pattern"]

        request = SendMessageRequest(
            id=str(uuid4()),
            params=MessageSendParams(
                message=Message(
                    messageId=str(uuid4()),
                    role=Role.user,
                    parts=[Part(TextPart(text=message_text))],
                    metadata=message_metadata if message_metadata else None,
                ),
            )
        )

        response = await client.send_message(request)
        logger.info(f"Response received from {agent_card.name}")

        if response.root.result and response.root.result.parts:
            for part in response.root.result.parts:
                if hasattr(part.root, "text"):
                    return {
                        "status": "success",
                        "response": part.root.text,
                        "agent": agent_card.name
                    }

        if response.root.error:
            raise A2AAgentError(str(response.root.error))

        return {"status": "error", "error": "No valid response", "agent": agent_card.name}

    except Exception as e:
        logger.error(f"Error communicating with {agent_card.name}: {e}")
        raise A2AAgentError(f"Failed to communicate with {agent_card.name}: {e}")


async def broadcast_message_to_agents(
    agent_cards: list[AgentCard],
    prompt: str,
    task_payload: Optional[Dict[str, Any]] = None,
) -> list[Dict[str, Any]]:
    """Send messages to multiple drone agents in parallel."""
    tasks = [send_message_to_agent(card, prompt, task_payload) for card in agent_cards]
    results = await asyncio.gather(*tasks, return_exceptions=True)

    processed = []
    for i, result in enumerate(results):
        if isinstance(result, Exception):
            processed.append({
                "status": "error",
                "error": str(result),
                "agent": agent_cards[i].name if i < len(agent_cards) else "unknown"
            })
        else:
            processed.append(result)
    return processed
