#!/usr/bin/env python3
"""Gateway Service - Main entry point for user requests."""

import os
import logging
from fastapi import FastAPI
from dotenv import load_dotenv

load_dotenv()

logging.basicConfig(level=logging.INFO)

app = FastAPI(
    title="Drone Search Gateway",
    version="1.0.0",
    description="Multi-drone aerial search system - User API",
)

from services.gateway.api.search import router as search_router
from services.gateway.api.status import router as status_router

app.include_router(search_router)
app.include_router(status_router)


@app.get("/health")
async def health():
    return {"status": "ok", "service": "gateway"}


if __name__ == "__main__":
    import uvicorn
    port = int(os.getenv("GATEWAY_PORT", "8080"))
    uvicorn.run(app, host="0.0.0.0", port=port)
