"""Shared factory for A2A transport."""

from typing import Optional
from agntcy_app_sdk.factory import AgntcyFactory

_factory: Optional[AgntcyFactory] = None


def set_factory(factory: AgntcyFactory):
    global _factory
    _factory = factory


def get_factory() -> AgntcyFactory:
    if _factory is None:
        return AgntcyFactory("planner.transport", enable_tracing=False)
    return _factory
