"""
Search Pattern Generators.

Generates waypoint sequences for different search patterns.
"""

import math
import logging
from typing import List, Tuple

from shared.schemas.zone import Zone

logger = logging.getLogger(__name__)


def generate_lawnmower(
    zone: Zone,
    spacing_m: float = 25.0,
    altitude_m: float = 20.0
) -> List[Tuple[float, float, float]]:
    """
    Generate a lawnmower (boustrophedon) search pattern.

    Creates parallel lines covering the zone, alternating direction.

    Args:
        zone: Zone to cover
        spacing_m: Distance between parallel lines in meters
        altitude_m: Flight altitude

    Returns:
        List of (lat, lon, alt) waypoints
    """
    waypoints = []
    num_lines = int(2 * zone.radius_m / spacing_m) + 1

    for i in range(num_lines):
        # Calculate offset from center
        offset_m = -zone.radius_m + i * spacing_m

        # Convert offset to lat/lon delta
        lat_delta = offset_m / 111320.0  # ~111320 m per degree latitude

        if i % 2 == 0:
            # West to East
            lon_start = zone.center_lon - zone.radius_m / (111320.0 * math.cos(math.radians(zone.center_lat)))
            lon_end = zone.center_lon + zone.radius_m / (111320.0 * math.cos(math.radians(zone.center_lat)))
        else:
            # East to West
            lon_end = zone.center_lon - zone.radius_m / (111320.0 * math.cos(math.radians(zone.center_lat)))
            lon_start = zone.center_lon + zone.radius_m / (111320.0 * math.cos(math.radians(zone.center_lat)))

        lat = zone.center_lat + lat_delta
        waypoints.append((lat, lon_start, altitude_m))
        waypoints.append((lat, lon_end, altitude_m))

    logger.info(f"Generated lawnmower pattern: {len(waypoints)} waypoints, {num_lines} lines")
    return waypoints


def generate_spiral(
    zone: Zone,
    spacing_m: float = 25.0,
    altitude_m: float = 20.0
) -> List[Tuple[float, float, float]]:
    """
    Generate a spiral search pattern from center outward.

    Args:
        zone: Zone to cover
        spacing_m: Distance between spiral loops in meters
        altitude_m: Flight altitude

    Returns:
        List of (lat, lon, alt) waypoints
    """
    waypoints = []
    max_radius = zone.radius_m
    points_per_loop = 16  # Waypoints per full circle
    num_loops = int(max_radius / spacing_m)

    for loop in range(num_loops):
        radius = spacing_m * (loop + 1)
        for point in range(points_per_loop):
            angle = 2 * math.pi * point / points_per_loop
            north_m = radius * math.cos(angle)
            east_m = radius * math.sin(angle)

            lat = zone.center_lat + north_m / 111320.0
            lon = zone.center_lon + east_m / (111320.0 * math.cos(math.radians(zone.center_lat)))
            waypoints.append((lat, lon, altitude_m))

    logger.info(f"Generated spiral pattern: {len(waypoints)} waypoints, {num_loops} loops")
    return waypoints


def generate_expanding_square(
    zone: Zone,
    spacing_m: float = 25.0,
    altitude_m: float = 20.0
) -> List[Tuple[float, float, float]]:
    """
    Generate an expanding square search pattern from center.

    Args:
        zone: Zone to cover
        spacing_m: Distance increment per expansion
        altitude_m: Flight altitude

    Returns:
        List of (lat, lon, alt) waypoints
    """
    waypoints = [(zone.center_lat, zone.center_lon, altitude_m)]
    max_radius = zone.radius_m

    step = 1
    current_north = 0.0
    current_east = 0.0
    directions = [(1, 0), (0, 1), (-1, 0), (0, -1)]  # N, E, S, W

    while step * spacing_m <= max_radius * 2:
        for direction_idx in range(4):
            dn, de = directions[direction_idx]
            moves = step if direction_idx < 2 else step
            if direction_idx >= 2:
                moves = step + 1

            for _ in range(moves):
                current_north += dn * spacing_m
                current_east += de * spacing_m

                lat = zone.center_lat + current_north / 111320.0
                lon = zone.center_lon + current_east / (111320.0 * math.cos(math.radians(zone.center_lat)))

                if abs(current_north) <= max_radius and abs(current_east) <= max_radius:
                    waypoints.append((lat, lon, altitude_m))

        step += 2

    logger.info(f"Generated expanding square pattern: {len(waypoints)} waypoints")
    return waypoints


PATTERN_GENERATORS = {
    "lawnmower": generate_lawnmower,
    "spiral": generate_spiral,
    "expanding_square": generate_expanding_square,
}


def generate_search_pattern(
    pattern_name: str,
    zone: Zone,
    spacing_m: float = 25.0,
    altitude_m: float = 20.0
) -> List[Tuple[float, float, float]]:
    """Generate waypoints for a named search pattern."""
    generator = PATTERN_GENERATORS.get(pattern_name)
    if generator is None:
        raise ValueError(f"Unknown search pattern: {pattern_name}. Available: {list(PATTERN_GENERATORS.keys())}")
    return generator(zone, spacing_m, altitude_m)
