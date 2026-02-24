#!/usr/bin/env python3
"""Planner Service - FastAPI server for drone search orchestration."""

import asyncio
import os
import logging
from uuid import uuid4
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field
from dotenv import load_dotenv

load_dotenv()

from shared.schemas import SearchRequest, SearchConstraints
from shared.discovery import StaticAgentDiscovery
from services.planner.agent_langgraph import LangGraphPlannerAgent

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(title="Drone Search Planner", version="1.0.0")

discovery = StaticAgentDiscovery()
planner = LangGraphPlannerAgent(discovery)


class SearchRequestAPI(BaseModel):
    prompt: str = Field(..., description="Natural language search command")
    min_confidence: float = Field(0.5, description="Minimum detection confidence")
    timeout_ms: int = Field(60000, description="Timeout in milliseconds")


@app.post("/v1/plan")
async def plan_search(req: SearchRequestAPI):
    """Plan and execute a drone search mission."""
    request_id = f"req-{uuid4().hex[:12]}"

    search_request = SearchRequest(
        request_id=request_id,
        prompt=req.prompt,
        constraints=SearchConstraints(
            min_confidence=req.min_confidence,
            timeout_ms=req.timeout_ms,
        ),
    )

    result = await planner.plan_and_execute(search_request)
    return result


@app.get("/health")
async def health():
    return {"status": "ok", "service": "planner"}


if __name__ == "__main__":
    import uvicorn
    port = int(os.getenv("PLANNER_PORT", "8083"))
    uvicorn.run(app, host="0.0.0.0", port=port)
