#!/usr/bin/env python3
"""
Server for Drone Charlie Search Agent (A2A SDK).
Same pattern as the existing medical agent server.
"""

import asyncio
import os
from uvicorn import Config, Server
from dotenv import load_dotenv

from a2a.server.apps import A2AStarletteApplication
from a2a.server.tasks import InMemoryTaskStore
from a2a.server.request_handlers import DefaultRequestHandler

from agntcy_app_sdk.semantic.a2a.protocol import A2AProtocol
from agntcy_app_sdk.app_sessions import AppContainer
from agntcy_app_sdk.factory import AgntcyFactory

from agents.drone_charlie.agent_executor_a2a import DroneAgentExecutor
from agents.drone_charlie.card import AGENT_CARD, AGENT_ID

try:
    from config.security_config import get_security_config
    SECURITY_CONFIG_AVAILABLE = True
except ImportError:
    SECURITY_CONFIG_AVAILABLE = False

load_dotenv()

DEFAULT_MESSAGE_TRANSPORT = os.getenv("DEFAULT_MESSAGE_TRANSPORT", "SLIM")
TRANSPORT_SERVER_ENDPOINT = os.getenv("TRANSPORT_SERVER_ENDPOINT", "http://localhost:46357")
FARM_BROADCAST_TOPIC = os.getenv("FARM_BROADCAST_TOPIC", "agents.broadcast")
ENABLE_HTTP = os.getenv("ENABLE_HTTP", "true").lower() in ("true", "1", "yes")
HTTP_PORT = int(os.getenv("DRONE_CHARLIE_HTTP_PORT", "9003"))
HTTP_HOST = "0.0.0.0"

security_config = None
if SECURITY_CONFIG_AVAILABLE:
    security_config = get_security_config()

try:
    from ioa_observe.sdk import Observe
    Observe.init(
        app_name="drone-charlie",
        api_endpoint=os.getenv("OTLP_HTTP_ENDPOINT", "http://localhost:4318"),
    )
    print("IOA Observe SDK initialized for Drone Charlie")
except ImportError:
    print("ioa-observe-sdk not installed, observability disabled")

factory = AgntcyFactory("agntcy_network.drone_charlie", enable_tracing=False)


async def run_http_server(server):
    try:
        config = Config(app=server.build(), host=HTTP_HOST, port=HTTP_PORT, loop="asyncio")
        userver = Server(config)
        await userver.serve()
    except Exception as e:
        print(f"HTTP server error: {e}")


async def run_transport(server, transport_type, endpoint):
    app_session = None
    try:
        personal_topic = A2AProtocol.create_agent_topic(AGENT_CARD)
        transport_kwargs = {"endpoint": endpoint, "name": f"default/default/{personal_topic}"}

        if transport_type.upper() == "SLIM" and security_config:
            transport_kwargs.update(security_config.get_slim_transport_kwargs())

        transport = factory.create_transport(transport_type, **transport_kwargs)

        if transport_type.upper() == "SLIM":
            app_session = factory.create_app_session(max_sessions=1)
            app_session.add_app_container("group_session", AppContainer(server, transport=transport))
            await app_session.start_session("group_session")
        else:
            app_session = factory.create_app_session(max_sessions=2)
            app_session.add_app_container("public_session", AppContainer(server, transport=transport, topic=FARM_BROADCAST_TOPIC))
            app_session.add_app_container("private_session", AppContainer(server, transport=transport, topic=personal_topic))
            await app_session.start_session("public_session")
            await app_session.start_session("private_session")

        print(f"A2A Transport started ({transport_type}): {personal_topic}")

    except Exception as e:
        print(f"Transport error: {e}")
        if app_session:
            await app_session.stop_all_sessions()


async def main(enable_http: bool):
    print("=" * 60)
    print(f"Drone Charlie Search Agent")
    print(f"Agent: {AGENT_ID}")
    print(f"HTTP: {enable_http} (port {HTTP_PORT})")
    print(f"Transport: {DEFAULT_MESSAGE_TRANSPORT}")
    print("=" * 60)

    request_handler = DefaultRequestHandler(
        agent_executor=DroneAgentExecutor(),
        task_store=InMemoryTaskStore(),
    )
    server = A2AStarletteApplication(agent_card=AGENT_CARD, http_handler=request_handler)

    tasks = []
    if enable_http:
        tasks.append(asyncio.create_task(run_http_server(server)))
    tasks.append(asyncio.create_task(run_transport(server, DEFAULT_MESSAGE_TRANSPORT, TRANSPORT_SERVER_ENDPOINT)))
    await asyncio.gather(*tasks)


if __name__ == "__main__":
    try:
        asyncio.run(main(ENABLE_HTTP))
    except KeyboardInterrupt:
        print("\nShutting down.")
