"""
Mission Executor.

Orchestrates a complete search mission: takeoff -> fly pattern -> detect -> land.
Combines PX4 controller, camera feed, and YOLO detector.

Supports MOCK_MODE (env var) for running without PX4/Gazebo.
In real mode, uses proximity-based detection as fallback when camera is unavailable.
"""

import asyncio
import math
import os
import time
import random
import logging
from datetime import datetime
from typing import List, Optional, Set

import cv2
import aiohttp

from shared.schemas.detection import Detection
from shared.schemas.result import SearchResult
from shared.schemas.mission import MissionPlan

logger = logging.getLogger(__name__)

# Gateway API for dashboard updates
GATEWAY_URL = os.getenv("GATEWAY_URL", "http://localhost:8080")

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

# Simulated ground targets with absolute GPS positions (hybrid mode).
# When a drone flies within DETECTION_RADIUS_M of a target, it "detects" it.
# This allows real PX4 flight + simulated detection without camera/ROS2.
DETECTION_RADIUS_M = 30.0

# Frame cropping: remove bottom portion to eliminate drone landing-gear false positives.
# Camera now tilted to 70deg (forward 20deg) so landing gear is completely out of view.
FRAME_CROP_BOTTOM_PCT = 0.0  # No cropping needed with 70deg camera angle

# GPS deduplication: detections within this distance are treated as the same object.
# 30 m covers most of a 40 m-radius zone so the same target seen from different
# waypoints will merge even though the drone's GPS position varies.
DEDUP_RADIUS_M = 30.0

# Label normalisation for dedup: VisDrone YOLO uses "pedestrian"/"people",
# while proximity fallback uses "person".  Map them to a common group so
# they can be merged.
LABEL_GROUP = {
    "pedestrian": "person",
    "people": "person",
    "van": "truck",       # close enough for dedup purposes
}

SIMULATED_GROUND_TARGETS = [
    {"label": "car",    "lat": 47.39846, "lon": 8.54573, "zone": "A"},  # SUV
    {"label": "person", "lat": 47.39869, "lon": 8.54540, "zone": "A"},
    {"label": "truck",  "lat": 47.39761, "lon": 8.54567, "zone": "B"},  # Pickup
    {"label": "person", "lat": 47.39783, "lon": 8.54547, "zone": "B"},
    {"label": "car",    "lat": 47.39689, "lon": 8.54587, "zone": "C"},  # Hatchback
    {"label": "person", "lat": 47.39671, "lon": 8.54553, "zone": "C"},
]


def _haversine_distance(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Calculate distance between two GPS points in meters."""
    R = 6371000
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2) ** 2
    return R * 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))


class MissionExecutor:
    """
    Executes a complete drone search mission.

    When MOCK_MODE=true, simulates the flight and returns pre-configured
    detection results without needing PX4, Gazebo, or YOLO.

    When MOCK_MODE=false, uses real PX4 flight. Detection uses:
    1. Camera + YOLO if ROS2 camera bridge is available
    2. Proximity-based simulated detection as fallback (hybrid mode)
    """

    def __init__(
        self,
        drone_id: str,
        system_address: str,
        camera_topic: str,
        yolo_model: str = "yolov8l-visdrone.pt",
        yolo_confidence: float = 0.08,
        grpc_port: int = 50051,
    ):
        self.drone_id = drone_id
        self.system_address = system_address
        self.camera_topic = camera_topic
        self.yolo_model = yolo_model
        self.yolo_confidence = yolo_confidence
        self._detected_target_ids: set = set()  # Track already-detected targets
        self._frame_counter = 0
        # Each run gets a unique subdirectory: captured_frames/<timestamp>_<drone>/
        project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        run_ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        drone_short = drone_id.split("-")[1] if "-" in drone_id else drone_id
        self._save_dir = os.path.join(project_root, "captured_frames", f"{run_ts}_{drone_short}")

        if not MOCK_MODE:
            from agents.common.px4_controller import PX4Controller
            from agents.common.camera_feed import CameraFeed
            from agents.common.detector import YOLODetector

            self.controller = PX4Controller(drone_id, grpc_port=grpc_port)
            self.camera = CameraFeed(drone_id, camera_topic)
            self.detector = YOLODetector(yolo_model, yolo_confidence)

    async def _push_status_to_dashboard(self, status: str, latitude: float = None,
                                        longitude: float = None, altitude: float = None,
                                        battery: float = None):
        """Push real-time status to dashboard API (non-blocking)."""
        try:
            data = {"drone_id": self.drone_id, "status": status}
            if latitude is not None:
                data["latitude"] = latitude
            if longitude is not None:
                data["longitude"] = longitude
            if altitude is not None:
                data["altitude"] = altitude
            if battery is not None:
                data["battery"] = battery

            async with aiohttp.ClientSession() as session:
                await session.post(
                    f"{GATEWAY_URL}/api/drones/update",
                    json=data,
                    timeout=aiohttp.ClientTimeout(total=2),
                )
        except Exception as e:
            # Don't fail the mission if dashboard update fails
            logger.debug(f"[{self.drone_id}] Dashboard update failed: {e}")

    async def _push_detection_to_dashboard(self, detection: Detection):
        """Push detection to dashboard API (non-blocking)."""
        try:
            data = {
                "drone_id": self.drone_id,
                "object_type": detection.label,
                "confidence": detection.confidence,
                "latitude": detection.gps_lat,
                "longitude": detection.gps_lon,
                "zone": self.drone_id.split("-")[1].upper() if "drone" in self.drone_id else "A",
            }

            async with aiohttp.ClientSession() as session:
                await session.post(
                    f"{GATEWAY_URL}/api/detections/report",
                    json=data,
                    timeout=aiohttp.ClientTimeout(total=2),
                )
        except Exception as e:
            logger.debug(f"[{self.drone_id}] Detection report failed: {e}")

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
        """Execute a real search mission with PX4 + camera/YOLO detection."""
        start_time = time.time()
        detections: List[Detection] = []
        waypoints_completed = 0
        self._detected_target_ids.clear()

        # Resolve YOLO target classes
        from agents.common.detector import YOLODetector
        target_classes = YOLODetector.resolve_target_classes(target_type)

        try:
            # Start camera feed
            self.camera.start()
            await asyncio.sleep(1.0)  # Let camera warm up

            await self.controller.connect(self.system_address)
            await asyncio.sleep(1.0)

            # Push status: taking off
            await self._push_status_to_dashboard("takeoff")

            await self.controller.arm_and_takeoff(mission.altitude_m)

            # Push status: flying
            await self._push_status_to_dashboard("flying", altitude=mission.altitude_m)

            for i, (lat, lon, alt) in enumerate(mission.waypoints):
                logger.info(f"[{self.drone_id}] Waypoint {i+1}/{len(mission.waypoints)}")

                # Detect continuously during flight to the waypoint
                async def _inflight_detect(cur_lat, cur_lon, cur_alt):
                    # Push real-time position
                    battery = None
                    try:
                        battery = await self.controller.get_battery()
                    except:
                        pass
                    await self._push_status_to_dashboard(
                        "searching", cur_lat, cur_lon, cur_alt, battery
                    )
                    new_dets = await self._detect_at_position(target_type, target_classes)
                    detections.extend(new_dets)
                    # Push detections to dashboard
                    for det in new_dets:
                        await self._push_detection_to_dashboard(det)

                await self.controller.goto_position(
                    lat, lon, alt, mission.speed_m_s,
                    on_progress=_inflight_detect,
                )
                waypoints_completed = i + 1

                # Also detect once upon arrival at the waypoint
                await asyncio.sleep(0.5)
                new_detections = await self._detect_at_position(target_type, target_classes)
                detections.extend(new_detections)

                # Push detections immediately
                for det in new_detections:
                    await self._push_detection_to_dashboard(det)

                if stop_on_first and detections:
                    logger.info(f"[{self.drone_id}] Target found! Stopping search.")
                    break

            # Push status: landing
            await self._push_status_to_dashboard("landing")

            await self.controller.land()

            # Push status: idle (landed)
            await self._push_status_to_dashboard("idle", altitude=0.0)

        except Exception as e:
            logger.error(f"[{self.drone_id}] Mission error: {e}")
            try:
                await self.controller.land()
            except Exception:
                pass
        finally:
            self.camera.stop()

        # Cluster + multi-frame confirmation: min_hits=1 means all detections are kept
        raw_count = len(detections)
        detections = self._deduplicate_detections(detections, min_hits=1)
        logger.info(
            f"[{self.drone_id}] Detection filter: {raw_count} raw -> {len(detections)} confirmed"
        )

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

    @staticmethod
    def _deduplicate_detections(
        detections: List[Detection], min_hits: int = 3
    ) -> List[Detection]:
        """Cluster detections by label-group + GPS proximity and apply multi-frame confirmation.

        A detection is only confirmed if it was seen in >= *min_hits* separate
        frames / waypoints.  One-off false positives (ground textures, shadows)
        are filtered out because they rarely repeat across multiple viewpoints.

        Returns the highest-confidence detection from each confirmed cluster.
        """
        if not detections:
            return []

        def _group(label: str) -> str:
            return LABEL_GROUP.get(label, label)

        # Sort by confidence descending so the best detection anchors each cluster
        sorted_dets = sorted(detections, key=lambda d: d.confidence, reverse=True)
        # Each cluster: [best_detection, hit_count]
        clusters: List[List] = []

        for det in sorted_dets:
            det_group = _group(det.label)
            merged = False
            for cluster in clusters:
                existing = cluster[0]
                if _group(existing.label) != det_group:
                    continue
                dist = _haversine_distance(
                    det.gps_lat, det.gps_lon, existing.gps_lat, existing.gps_lon
                )
                if dist <= DEDUP_RADIUS_M:
                    cluster[1] += 1  # existing already has highest conf
                    merged = True
                    break
            if not merged:
                clusters.append([det, 1])

        # Only keep clusters with enough independent observations
        confirmed = [det for det, hits in clusters if hits >= min_hits]

        logger.info(
            f"Dedup clusters: {[(c[0].label, c[1]) for c in clusters]} "
            f"(min_hits={min_hits}, confirmed={len(confirmed)})"
        )

        return confirmed

    async def _detect_at_position(
        self,
        target_type: str = "any",
        target_classes: Optional[Set[str]] = None,
    ) -> List[Detection]:
        """
        Detect targets at current drone position.

        Uses camera + YOLO as primary detection method.
        Falls back to proximity-based detection if no camera frame available.
        """
        try:
            lat, lon, alt = await self.controller.get_position()
        except Exception:
            return []

        detections = []

        # --- Primary: Camera + YOLO detection ---
        # Only use YOLO when the camera feed is live (relay is actively updating).
        # A stale relay file means image_relay.py stopped; skip to proximity fallback.
        frame = self.camera.get_latest_frame() if self.camera.frame_is_fresh else None
        if frame is not None:
            # Save original frame for inspection
            self._frame_counter += 1
            os.makedirs(self._save_dir, exist_ok=True)
            save_path = os.path.join(self._save_dir, f"frame_{self._frame_counter:04d}.jpg")
            cv2.imwrite(save_path, frame)

            # Crop bottom portion to remove drone landing-gear legs
            h = frame.shape[0]
            crop_h = int(h * (1.0 - FRAME_CROP_BOTTOM_PCT))
            cropped_frame = frame[:crop_h, :]

            yolo_results = self.detector.detect(cropped_frame, target_classes)
            for label, confidence, bbox in yolo_results:
                detections.append(Detection(
                    label=label,
                    confidence=round(confidence, 3),
                    gps_lat=round(lat, 6),
                    gps_lon=round(lon, 6),
                    altitude=alt,
                    bbox=bbox,
                    snapshot_base64=None,
                ))
                logger.info(
                    f"[{self.drone_id}] YOLO DETECTION: {label} "
                    f"(conf={confidence:.3f}) at ({lat:.6f}, {lon:.6f})"
                )
            # Return YOLO detections (no proximity fallback)
            return detections

        # --- Proximity fallback disabled ---
        # Only YOLO camera-based detection is used now.
        return detections
