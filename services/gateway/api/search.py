"""Search API endpoint."""

import os
import logging
from uuid import uuid4
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
import aiohttp

logger = logging.getLogger(__name__)

router = APIRouter()

PLANNER_URL = os.getenv("PLANNER_URL", "http://localhost:8083")


class SearchRequestAPI(BaseModel):
    prompt: str = Field(..., description="Natural language search command")
    min_confidence: float = Field(0.5, ge=0, le=1)
    timeout_ms: int = Field(1800000, ge=1000)  # 30 min default for real flight missions


@router.post("/v1/search")
async def search(request: SearchRequestAPI):
    """
    Accept natural language search command and forward to planner.

    Example: {"prompt": "find a tank in area A"}
    """
    logger.info(f"Search request: {request.prompt}")

    try:
        async with aiohttp.ClientSession() as session:
            async with session.post(
                f"{PLANNER_URL}/v1/plan",
                json=request.model_dump(),
                timeout=aiohttp.ClientTimeout(total=request.timeout_ms / 1000 + 10),
            ) as resp:
                if resp.status != 200:
                    raise HTTPException(status_code=resp.status, detail="Planner error")
                return await resp.json()
    except aiohttp.ClientError as e:
        logger.error(f"Planner communication error: {e}")
        raise HTTPException(status_code=503, detail=f"Planner unavailable: {e}")
