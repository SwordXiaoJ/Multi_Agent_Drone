"""
Mission Executor.

Orchestrates a complete search mission: takeoff -> fly pattern -> detect -> land.
Combines PX4 controller, camera feed, and YOLO detector.

Supports MOCK_MODE (env var) for running without PX4/Gazebo.
"""

import asyncio
import os
import time
import random
import logging
from typing import List, Optional, Set

from shared.schemas.detection import Detection
from shared.schemas.result import SearchResult
from shared.schemas.mission import MissionPlan

logger = logging.getLogger(__name__)

MOCK_MODE = os.getenv("MOCK_MODE", "true").lower() in ("true", "1", "yes")

# Pre-defined mock targets per zone (matches Gazebo SDF world)
MOCK_ZONE_TARGETS = {
    "A": [
        {"label": "tank", "confidence": 0.87, "lat_offset": 0.00018, "lon_offset": 0.00025},
    ],
    "B": [
        {"label": "vehicle", "confidence": 0.82, "lat_offset": -0.00013, "lon_offset": -0.00012},
    ],
    "C": [
        {"label": "vehicle", "confidence": 0.79, "lat_offset": 0.00027, "lon_offset": -0.00015},
    ],
}


class MissionExecutor:
    """
    Executes a complete drone search mission.

    When MOCK_MODE=true, simulates the flight and returns pre-configured
    detection results without needing PX4, Gazebo, or YOLO.

    When MOCK_MODE=false, uses real PX4 + camera + YOLO for live missions.
    """

    def __init__(
        self,
        drone_id: str,
        system_address: str,
        camera_topic: str,
        yolo_model: str = "yolov8n.pt",
        yolo_confidence: float = 0.5,
    ):
        self.drone_id = drone_id
        self.system_address = system_address
        self.camera_topic = camera_topic
        self.yolo_model = yolo_model
        self.yolo_confidence = yolo_confidence

        if not MOCK_MODE:
            from agents.common.px4_controller import PX4Controller
            from agents.common.camera_feed import CameraFeed
            from agents.common.detector import YOLODetector

            self.controller = PX4Controller(drone_id)
            self.camera = CameraFeed(drone_id, camera_topic)
            self.detector = YOLODetector(yolo_model, yolo_confidence)

    async def execute(
        self,
        mission: MissionPlan,
        target_type: str = "any",
        stop_on_first: bool = False,
    ) -> SearchResult:
        """Execute a full search mission (mock or real)."""
        if MOCK_MODE:
            return await self._execute_mock(mission, target_type)
        else:
            return await self._execute_real(mission, target_type, stop_on_first)

    # ==================== MOCK MODE ====================

    async def _execute_mock(
        self,
        mission: MissionPlan,
        target_type: str = "any",
    ) -> SearchResult:
        """Simulate a search mission without real hardware."""
        start_time = time.time()
        zone_name = mission.zone.name if mission.zone else "A"

        logger.info(f"[{self.drone_id}] MOCK: Starting simulated mission in zone {zone_name}")
        logger.info(f"[{self.drone_id}] MOCK: Pattern={mission.search_pattern}, "
                     f"Waypoints={len(mission.waypoints)}, Altitude={mission.altitude_m}m")

        # Simulate flight time (small delay per waypoint)
        total_waypoints = len(mission.waypoints)
        for i in range(total_waypoints):
            if i % 5 == 0:
                logger.info(f"[{self.drone_id}] MOCK: Waypoint {i+1}/{total_waypoints}")
            await asyncio.sleep(0.05)

        # Generate mock detections based on zone
        detections = self._generate_mock_detections(mission, target_type)

        # Simulated flight time (would be ~2-5 min in real missions)
        simulated_flight_time_ms = total_waypoints * 300 + random.randint(1000, 3000)

        result = SearchResult(
            request_id=mission.drone_id,
            agent_id=self.drone_id,
            detections=detections,
            area_covered_pct=100.0,
            mission_time_ms=simulated_flight_time_ms,
            search_pattern=mission.search_pattern,
            waypoints_completed=total_waypoints,
            waypoints_total=total_waypoints,
            drone_battery_pct=round(random.uniform(72.0, 95.0), 1),
        )

        logger.info(f"[{self.drone_id}] MOCK: Mission complete. "
                     f"Detections={len(detections)}, Coverage=100%, "
                     f"Time={simulated_flight_time_ms}ms")

        return result

    def _generate_mock_detections(
        self,
        mission: MissionPlan,
        target_type: str,
    ) -> List[Detection]:
        """Generate realistic mock detections based on zone contents."""
        zone_name = mission.zone.name if mission.zone else "A"
        zone_targets = MOCK_ZONE_TARGETS.get(zone_name, [])
        zone_center_lat = mission.zone.center_lat if mission.zone else 47.3977
        zone_center_lon = mission.zone.center_lon if mission.zone else 8.5456

        detections = []
        for target in zone_targets:
            # Check if this target matches what we're looking for
            if target_type != "any":
                related = {
                    "tank": ["tank"],
                    "vehicle": ["vehicle", "car", "truck"],
                    "person": ["person", "personnel"],
                }
                target_matches = related.get(target_type, [target_type])
                if target["label"] not in target_matches:
                    continue

            # Add noise to confidence and position
            confidence = target["confidence"] + random.uniform(-0.05, 0.05)
            confidence = max(0.5, min(0.99, confidence))

            gps_lat = zone_center_lat + target["lat_offset"] + random.uniform(-0.00002, 0.00002)
            gps_lon = zone_center_lon + target["lon_offset"] + random.uniform(-0.00002, 0.00002)

            detections.append(Detection(
                label=target["label"],
                confidence=round(confidence, 3),
                gps_lat=round(gps_lat, 6),
                gps_lon=round(gps_lon, 6),
                altitude=mission.altitude_m,
                bbox=[120.0, 85.0, 340.0, 265.0],
                snapshot_base64=None,
            ))

            logger.info(
                f"[{self.drone_id}] MOCK DETECTION: {target['label']} "
                f"(conf={confidence:.3f}) at ({gps_lat:.6f}, {gps_lon:.6f})"
            )

        return detections

    # ==================== REAL MODE ====================

    async def _execute_real(
        self,
        mission: MissionPlan,
        target_type: str = "any",
        stop_on_first: bool = False,
    ) -> SearchResult:
        """Execute a real search mission with PX4 + camera + YOLO."""
        import cv2
        import base64
        from agents.common.detector import YOLODetector

        start_time = time.time()
        detections: List[Detection] = []
        waypoints_completed = 0
        target_classes = YOLODetector.resolve_target_classes(target_type)

        try:
            await self.controller.connect(self.system_address)
            self.camera.start()
            await asyncio.sleep(1.0)
            await self.controller.arm_and_takeoff(mission.altitude_m)

            for i, (lat, lon, alt) in enumerate(mission.waypoints):
                logger.info(f"[{self.drone_id}] Waypoint {i+1}/{len(mission.waypoints)}")
                await self.controller.goto_position(lat, lon, alt, mission.speed_m_s)
                waypoints_completed = i + 1

                await asyncio.sleep(0.5)
                new_detections = await self._detect_at_position_real(target_classes)
                detections.extend(new_detections)

                if stop_on_first and detections:
                    logger.info(f"[{self.drone_id}] Target found! Stopping search.")
                    break

            await self.controller.land()

        except Exception as e:
            logger.error(f"[{self.drone_id}] Mission error: {e}")
            try:
                await self.controller.land()
            except Exception:
                pass
        finally:
            self.camera.stop()

        mission_time_ms = int((time.time() - start_time) * 1000)
        area_covered = (waypoints_completed / max(len(mission.waypoints), 1)) * 100

        try:
            battery = await self.controller.get_battery()
        except Exception:
            battery = 0.0

        return SearchResult(
            request_id=mission.drone_id,
            agent_id=self.drone_id,
            detections=detections,
            area_covered_pct=area_covered,
            mission_time_ms=mission_time_ms,
            search_pattern=mission.search_pattern,
            waypoints_completed=waypoints_completed,
            waypoints_total=len(mission.waypoints),
            drone_battery_pct=battery,
        )

    async def _detect_at_position_real(
        self,
        target_classes: Optional[Set[str]] = None,
    ) -> List[Detection]:
        """Run detection at current position (real mode)."""
        import cv2
        import base64

        frame = self.camera.get_latest_frame()
        if frame is None:
            return []

        raw_detections = self.detector.detect(frame, target_classes)
        if not raw_detections:
            return []

        try:
            lat, lon, alt = await self.controller.get_position()
        except Exception:
            lat, lon, alt = 0.0, 0.0, 0.0

        detections = []
        for label, confidence, bbox in raw_detections:
            snapshot = None
            try:
                _, buffer = cv2.imencode(".jpg", frame)
                snapshot = base64.b64encode(buffer).decode("utf-8")
            except Exception:
                pass

            detections.append(Detection(
                label=label,
                confidence=confidence,
                gps_lat=lat,
                gps_lon=lon,
                altitude=alt,
                bbox=bbox,
                snapshot_base64=snapshot,
            ))
            logger.info(f"[{self.drone_id}] Detected: {label} ({confidence:.2f}) at ({lat:.6f}, {lon:.6f})")

        return detections
