#!/usr/bin/env python3
"""
Video Streaming Service for Dashboard.

Subscribes to ZeroMQ camera feeds and provides MJPEG streaming endpoints.
This allows the dashboard to display live camera feeds from all drones.
"""

import asyncio
import logging
import os
from typing import Dict
import zmq
import numpy as np
from fastapi import FastAPI, Response
from fastapi.responses import StreamingResponse
import cv2

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(title="Drone Video Streaming Service")

# Map drone names to ZeroMQ ports (must match image_relay.py)
DRONE_PORTS = {
    "alpha": 5555,
    "bravo": 5556,
    "charlie": 5557,
}

# Global frame storage (latest frame from each drone)
latest_frames: Dict[str, bytes] = {
    "alpha": None,
    "bravo": None,
    "charlie": None,
}


class ZeroMQSubscriber:
    """Subscribe to ZeroMQ camera feed and update latest frame."""

    def __init__(self, drone_name: str, port: int):
        self.drone_name = drone_name
        self.port = port
        self.context = zmq.Context()
        self.socket = self.context.socket(zmq.SUB)
        self.socket.connect(f"tcp://127.0.0.1:{port}")
        self.socket.setsockopt(zmq.SUBSCRIBE, b"")
        self.socket.setsockopt(zmq.RCVTIMEO, 1000)  # 1 second timeout
        self.running = False

    async def start(self):
        """Start receiving frames in background."""
        self.running = True
        asyncio.create_task(self._receive_loop())
        logger.info(f"Started ZeroMQ subscriber for {self.drone_name} on port {self.port}")

    async def _receive_loop(self):
        """Continuously receive frames from ZeroMQ."""
        while self.running:
            try:
                # Receive JPEG-encoded frame
                jpg_bytes = self.socket.recv()

                # Store latest frame
                latest_frames[self.drone_name] = jpg_bytes

            except zmq.Again:
                # Timeout, no frame available
                await asyncio.sleep(0.1)
            except Exception as e:
                logger.error(f"Error receiving frame from {self.drone_name}: {e}")
                await asyncio.sleep(0.5)

    def stop(self):
        """Stop receiving frames."""
        self.running = False
        self.socket.close()
        self.context.term()


# Global subscribers
subscribers: Dict[str, ZeroMQSubscriber] = {}


@app.on_event("startup")
async def startup_event():
    """Start all ZeroMQ subscribers on service startup."""
    for drone_name, port in DRONE_PORTS.items():
        subscriber = ZeroMQSubscriber(drone_name, port)
        await subscriber.start()
        subscribers[drone_name] = subscriber

    logger.info("Video streaming service started")


@app.on_event("shutdown")
async def shutdown_event():
    """Stop all subscribers on shutdown."""
    for subscriber in subscribers.values():
        subscriber.stop()
    logger.info("Video streaming service stopped")


def generate_mjpeg_stream(drone_name: str):
    """
    Generate MJPEG stream for a specific drone.

    MJPEG format: send JPEG frames with multipart/x-mixed-replace boundary.
    """
    while True:
        frame = latest_frames.get(drone_name)

        if frame is None:
            # No frame yet, send placeholder
            placeholder = create_placeholder_frame(drone_name)
            _, buffer = cv2.imencode('.jpg', placeholder)
            frame = buffer.tobytes()

        # MJPEG multipart format
        yield (b'--frame\r\n'
               b'Content-Type: image/jpeg\r\n\r\n' + frame + b'\r\n')

        # Limit frame rate to ~10fps
        import time
        time.sleep(0.1)


def create_placeholder_frame(drone_name: str):
    """Create a placeholder image when no camera feed is available."""
    img = np.zeros((480, 640, 3), dtype=np.uint8)

    # Add text
    font = cv2.FONT_HERSHEY_SIMPLEX
    text = f"Waiting for {drone_name.upper()}..."
    text_size = cv2.getTextSize(text, font, 1, 2)[0]
    text_x = (640 - text_size[0]) // 2
    text_y = (480 + text_size[1]) // 2

    cv2.putText(img, text, (text_x, text_y), font, 1, (200, 200, 200), 2)

    return img


@app.get("/")
async def root():
    """Health check endpoint."""
    return {
        "status": "ok",
        "service": "video_stream",
        "drones": list(DRONE_PORTS.keys()),
        "streams": {
            name: "available" if latest_frames[name] is not None else "waiting"
            for name in DRONE_PORTS.keys()
        }
    }


@app.get("/stream/{drone_name}")
async def stream_video(drone_name: str):
    """
    Stream live video from a specific drone as MJPEG.

    Usage: <img src="http://localhost:8081/stream/alpha" />
    """
    if drone_name not in DRONE_PORTS:
        return Response(
            content=f"Unknown drone: {drone_name}. Valid: {list(DRONE_PORTS.keys())}",
            status_code=404
        )

    return StreamingResponse(
        generate_mjpeg_stream(drone_name),
        media_type="multipart/x-mixed-replace; boundary=frame"
    )


@app.get("/snapshot/{drone_name}")
async def get_snapshot(drone_name: str):
    """
    Get a single snapshot (JPEG) from a specific drone.

    Usage: <img src="http://localhost:8081/snapshot/alpha" />
    """
    if drone_name not in DRONE_PORTS:
        return Response(
            content=f"Unknown drone: {drone_name}",
            status_code=404
        )

    frame = latest_frames.get(drone_name)

    if frame is None:
        # Return placeholder
        placeholder = create_placeholder_frame(drone_name)
        _, buffer = cv2.imencode('.jpg', placeholder)
        frame = buffer.tobytes()

    return Response(content=frame, media_type="image/jpeg")


if __name__ == "__main__":
    import uvicorn
    port = int(os.getenv("VIDEO_STREAM_PORT", "8081"))
    uvicorn.run(app, host="0.0.0.0", port=port)
