"""
PX4 Drone Controller using MAVSDK-Python.

Provides high-level drone control: connect, arm, takeoff, goto, waypoint mission, land.
Each drone agent connects to its own PX4 SITL instance.
"""

import asyncio
import logging
from typing import Optional, Tuple, List

from mavsdk import System
from mavsdk.offboard import PositionNedYaw, VelocityNedYaw, OffboardError
from mavsdk.action import ActionError

logger = logging.getLogger(__name__)


class PX4Controller:
    """
    High-level PX4 drone controller.

    Usage:
        controller = PX4Controller("drone-alpha")
        await controller.connect("udp://:14540")
        await controller.arm_and_takeoff(20.0)
        await controller.goto_position(47.3977, 8.5456, 20.0)
        await controller.land()
    """

    def __init__(self, drone_id: str, grpc_port: int = 50051):
        self.drone_id = drone_id
        self.system = System(port=grpc_port)
        self._connected = False
        self._armed = False

    async def connect(self, system_address: str, timeout_s: float = 30.0):
        """Connect to PX4 SITL instance."""
        logger.info(f"[{self.drone_id}] Connecting to PX4 at {system_address}...")
        await self.system.connect(system_address=system_address)

        # Wait for connection
        async for state in self.system.core.connection_state():
            if state.is_connected:
                logger.info(f"[{self.drone_id}] Connected to PX4")
                self._connected = True
                break

        # Wait for GPS fix
        logger.info(f"[{self.drone_id}] Waiting for GPS fix...")
        async for health in self.system.telemetry.health():
            if health.is_global_position_ok and health.is_home_position_ok:
                logger.info(f"[{self.drone_id}] GPS fix acquired")
                break

    async def arm_and_takeoff(self, altitude_m: float = 20.0):
        """Arm the drone and take off to specified altitude."""
        logger.info(f"[{self.drone_id}] Arming and taking off to {altitude_m}m...")

        await self.system.action.set_takeoff_altitude(altitude_m)
        await self.system.action.arm()
        self._armed = True
        await self.system.action.takeoff()

        # Wait until target altitude reached (within 1m)
        async for position in self.system.telemetry.position():
            if position.relative_altitude_m >= altitude_m - 1.0:
                logger.info(f"[{self.drone_id}] Reached altitude {position.relative_altitude_m:.1f}m")
                break

    async def goto_position(self, lat: float, lon: float, alt: float,
                            speed_m_s: float = 5.0, on_progress=None):
        """Fly to a GPS position.

        Args:
            lat, lon: Target GPS coordinates
            alt: Target altitude AGL (relative to ground, meters)
            speed_m_s: Flight speed (not used by goto_location, kept for API compat)
            on_progress: Optional async callback(lat, lon, alt) called every ~1s during flight
        """
        # goto_location needs absolute altitude (AMSL).
        # Get current absolute altitude and compute the offset.
        async for position in self.system.telemetry.position():
            abs_alt = position.absolute_altitude_m
            rel_alt = position.relative_altitude_m
            ground_alt = abs_alt - rel_alt
            target_abs_alt = ground_alt + alt
            break

        logger.info(
            f"[{self.drone_id}] Going to ({lat:.6f}, {lon:.6f}, "
            f"{alt:.1f}m AGL / {target_abs_alt:.1f}m AMSL)..."
        )
        await self.system.action.goto_location(lat, lon, target_abs_alt, 0.0)

        # Wait until close to target, calling on_progress during flight
        while True:
            async for position in self.system.telemetry.position():
                dist = self._haversine_distance(
                    position.latitude_deg, position.longitude_deg, lat, lon
                )
                if dist < 2.0:  # Within 2m
                    logger.info(f"[{self.drone_id}] Reached waypoint")
                    return
                if on_progress:
                    await on_progress(
                        position.latitude_deg,
                        position.longitude_deg,
                        position.relative_altitude_m,
                    )
                break
            await asyncio.sleep(1.0)

    async def follow_waypoints(self, waypoints: List[Tuple[float, float, float]], speed_m_s: float = 5.0):
        """
        Execute a list of waypoints sequentially.

        Args:
            waypoints: List of (lat, lon, alt) tuples
            speed_m_s: Flight speed
        """
        logger.info(f"[{self.drone_id}] Following {len(waypoints)} waypoints...")
        for i, (lat, lon, alt) in enumerate(waypoints):
            logger.info(f"[{self.drone_id}] Waypoint {i+1}/{len(waypoints)}")
            await self.goto_position(lat, lon, alt, speed_m_s)

    async def get_position(self) -> Tuple[float, float, float]:
        """Get current GPS position (lat, lon, alt)."""
        async for position in self.system.telemetry.position():
            return (
                position.latitude_deg,
                position.longitude_deg,
                position.relative_altitude_m
            )

    async def get_battery(self) -> float:
        """Get remaining battery percentage."""
        async for battery in self.system.telemetry.battery():
            return battery.remaining_percent * 100

    async def land(self):
        """Land the drone."""
        logger.info(f"[{self.drone_id}] Landing...")
        await self.system.action.land()

        # Wait for disarm
        async for armed in self.system.telemetry.armed():
            if not armed:
                logger.info(f"[{self.drone_id}] Landed and disarmed")
                self._armed = False
                break

    async def return_to_launch(self):
        """Return to launch position and land."""
        logger.info(f"[{self.drone_id}] Returning to launch...")
        await self.system.action.return_to_launch()

    @staticmethod
    def _haversine_distance(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
        """Calculate distance between two GPS points in meters."""
        import math
        R = 6371000  # Earth radius in meters
        phi1, phi2 = math.radians(lat1), math.radians(lat2)
        dphi = math.radians(lat2 - lat1)
        dlambda = math.radians(lon2 - lon1)

        a = math.sin(dphi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2) ** 2
        return R * 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))

    @property
    def is_connected(self) -> bool:
        return self._connected

    @property
    def is_armed(self) -> bool:
        return self._armed
