"""
Route optimizer integrating with OSRM for optimal territory capture routing.

Uses the OSRM Trip API to find the best ordering of territories to visit,
then the Route API to compute the detailed polyline. Falls back to simple
Haversine-based straight-line routes when OSRM is unreachable.
"""

import logging
import math
from typing import Any, Dict, List, Optional, Tuple

import h3
import httpx

from app.core.config import settings

logger = logging.getLogger(__name__)


def _haversine_km(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    """Great-circle distance between two points in kilometres."""
    R = 6371.0
    dlat = math.radians(lat2 - lat1)
    dlng = math.radians(lng2 - lng1)
    a = (
        math.sin(dlat / 2) ** 2
        + math.cos(math.radians(lat1))
        * math.cos(math.radians(lat2))
        * math.sin(dlng / 2) ** 2
    )
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
    return R * c


def _h3_to_centroid(h3_index: str) -> Tuple[float, float]:
    """Convert an H3 index to its centroid (lat, lng)."""
    lat, lng = h3.cell_to_latlng(h3_index)
    return (lat, lng)


def _build_straight_line_route(
    start_coords: Tuple[float, float],
    territory_coords: List[Tuple[float, float]],
) -> Dict[str, Any]:
    """
    Build a fallback straight-line route using nearest-neighbour ordering
    when OSRM is unavailable.
    """
    if not territory_coords:
        return {
            "total_distance_km": 0.0,
            "estimated_duration_min": 0.0,
            "waypoints": [],
            "route_geojson": None,
            "territories_on_route": 0,
        }

    # Nearest-neighbour greedy ordering
    remaining = list(territory_coords)
    ordered: List[Tuple[float, float]] = []
    current = start_coords

    while remaining:
        nearest_idx = 0
        nearest_dist = float("inf")
        for i, coord in enumerate(remaining):
            d = _haversine_km(current[0], current[1], coord[0], coord[1])
            if d < nearest_dist:
                nearest_dist = d
                nearest_idx = i
        ordered.append(remaining.pop(nearest_idx))
        current = ordered[-1]

    # Calculate total distance
    total_distance = 0.0
    prev = start_coords
    for coord in ordered:
        total_distance += _haversine_km(prev[0], prev[1], coord[0], coord[1])
        prev = coord

    # Estimate duration: average running pace of 6 min/km
    estimated_duration = total_distance * 6.0

    # Build waypoints
    waypoints = [
        {
            "latitude": start_coords[0],
            "longitude": start_coords[1],
            "h3_index": None,
            "order": 0,
        }
    ]
    for i, coord in enumerate(ordered, start=1):
        waypoints.append(
            {
                "latitude": coord[0],
                "longitude": coord[1],
                "h3_index": None,
                "order": i,
            }
        )

    # Build GeoJSON LineString
    coordinates = [[start_coords[1], start_coords[0]]]  # [lng, lat]
    for coord in ordered:
        coordinates.append([coord[1], coord[0]])

    route_geojson = {
        "type": "Feature",
        "geometry": {
            "type": "LineString",
            "coordinates": coordinates,
        },
        "properties": {
            "distance_km": round(total_distance, 3),
            "duration_min": round(estimated_duration, 1),
            "source": "straight_line_fallback",
        },
    }

    return {
        "total_distance_km": round(total_distance, 3),
        "estimated_duration_min": round(estimated_duration, 1),
        "waypoints": waypoints,
        "route_geojson": route_geojson,
        "territories_on_route": len(ordered),
    }


def _decode_osrm_geometry(geometry: str) -> List[List[float]]:
    """
    Decode a polyline6 encoded geometry string into a list of [lng, lat] coords.

    OSRM uses polyline encoding with precision 5 (or 6 for some configs).
    This implementation handles precision-5 (standard Google polyline).
    """
    coords: List[List[float]] = []
    index = 0
    lat = 0
    lng = 0
    length = len(geometry)

    while index < length:
        # Decode latitude
        shift = 0
        result = 0
        while True:
            b = ord(geometry[index]) - 63
            index += 1
            result |= (b & 0x1F) << shift
            shift += 5
            if b < 0x20:
                break
        dlat = ~(result >> 1) if (result & 1) else (result >> 1)
        lat += dlat

        # Decode longitude
        shift = 0
        result = 0
        while True:
            b = ord(geometry[index]) - 63
            index += 1
            result |= (b & 0x1F) << shift
            shift += 5
            if b < 0x20:
                break
        dlng = ~(result >> 1) if (result & 1) else (result >> 1)
        lng += dlng

        coords.append([lng / 1e5, lat / 1e5])

    return coords


class RouteOptimizer:
    """
    Optimizes running routes through territory centroids using OSRM.

    Falls back to nearest-neighbour straight-line routing when the OSRM
    service is not reachable.
    """

    def __init__(self, osrm_base_url: Optional[str] = None) -> None:
        self.osrm_base_url = (osrm_base_url or settings.OSRM_BASE_URL).rstrip("/")
        self._client: Optional[httpx.AsyncClient] = None

    async def _get_client(self) -> httpx.AsyncClient:
        """Lazy-initialise the shared httpx async client."""
        if self._client is None or self._client.is_closed:
            self._client = httpx.AsyncClient(timeout=15.0)
        return self._client

    async def close(self) -> None:
        """Close the underlying HTTP client."""
        if self._client and not self._client.is_closed:
            await self._client.close()

    # ── Public API ─────────────────────────────────────────────────────

    async def optimize_territory_route(
        self,
        start_coords: Tuple[float, float],
        territory_coords: List[Tuple[float, float]],
    ) -> Dict[str, Any]:
        """
        Compute an optimised running route from *start_coords* through all
        *territory_coords* (centroids).

        Parameters
        ----------
        start_coords : tuple[float, float]
            Starting position as ``(lat, lng)``.
        territory_coords : list[tuple[float, float]]
            List of territory centroid positions as ``(lat, lng)`` tuples.

        Returns
        -------
        dict
            Keys: ``total_distance_km``, ``estimated_duration_min``,
            ``waypoints``, ``route_geojson``, ``territories_on_route``.
        """
        if not territory_coords:
            return {
                "total_distance_km": 0.0,
                "estimated_duration_min": 0.0,
                "waypoints": [],
                "route_geojson": None,
                "territories_on_route": 0,
            }

        try:
            # Step 1: Use OSRM Trip API to get optimal ordering
            optimal_order = await self._get_optimal_order(
                start_coords, territory_coords
            )

            # Step 2: Use OSRM Route API for the actual path with the
            # optimal ordering
            route_result = await self._get_route(start_coords, optimal_order)
            return route_result

        except Exception as exc:
            logger.warning(
                "OSRM route optimization failed (%s), falling back to "
                "straight-line route",
                exc,
            )
            return _build_straight_line_route(start_coords, territory_coords)

    # ── OSRM Trip API ──────────────────────────────────────────────────

    async def _get_optimal_order(
        self,
        start_coords: Tuple[float, float],
        territory_coords: List[Tuple[float, float]],
    ) -> List[Tuple[float, float]]:
        """
        Call the OSRM Trip API to find the optimal visitation order.

        The Trip API solves a Travelling Salesman Problem variant and
        returns waypoints in the best ordering.
        """
        # Build coordinate string: lng,lat;lng,lat;...
        all_coords = [start_coords] + territory_coords
        coords_str = ";".join(
            f"{coord[1]},{coord[0]}" for coord in all_coords
        )

        url = (
            f"{self.osrm_base_url}/trip/v1/foot/{coords_str}"
            f"?source=first&roundtrip=false&geometries=polyline"
            f"&overview=full"
        )

        client = await self._get_client()
        response = await client.get(url)
        response.raise_for_status()
        data = response.json()

        if data.get("code") != "Ok":
            raise ValueError(
                f"OSRM Trip API error: {data.get('code')} – "
                f"{data.get('message', 'unknown')}"
            )

        # Extract ordered waypoints (skip the starting point at index 0)
        trip_waypoints = data.get("waypoints", [])

        # Sort by waypoint_index to get the optimal order
        sorted_waypoints = sorted(
            trip_waypoints, key=lambda w: w.get("waypoint_index", 0)
        )

        # Map back to (lat, lng) – skip the first (start point)
        ordered_coords: List[Tuple[float, float]] = []
        for wp in sorted_waypoints:
            loc = wp["location"]  # [lng, lat]
            lat, lng = loc[1], loc[0]
            # Skip the start point (close enough check)
            dist_to_start = _haversine_km(
                lat, lng, start_coords[0], start_coords[1]
            )
            if dist_to_start < 0.01:  # within ~10m
                continue
            ordered_coords.append((lat, lng))

        # If somehow we lost all coords, fallback to original order
        if not ordered_coords:
            ordered_coords = list(territory_coords)

        return ordered_coords

    # ── OSRM Route API ─────────────────────────────────────────────────

    async def _get_route(
        self,
        start_coords: Tuple[float, float],
        ordered_coords: List[Tuple[float, float]],
    ) -> Dict[str, Any]:
        """
        Call the OSRM Route API to get the actual navigable route through
        the optimally ordered waypoints.
        """
        all_coords = [start_coords] + ordered_coords
        coords_str = ";".join(
            f"{coord[1]},{coord[0]}" for coord in all_coords
        )

        url = (
            f"{self.osrm_base_url}/route/v1/foot/{coords_str}"
            f"?overview=full&geometries=polyline&steps=false"
        )

        client = await self._get_client()
        response = await client.get(url)
        response.raise_for_status()
        data = response.json()

        if data.get("code") != "Ok":
            raise ValueError(
                f"OSRM Route API error: {data.get('code')} – "
                f"{data.get('message', 'unknown')}"
            )

        route = data["routes"][0]
        distance_m = route["distance"]  # metres
        duration_s = route["duration"]  # seconds

        total_distance_km = round(distance_m / 1000.0, 3)
        estimated_duration_min = round(duration_s / 60.0, 1)

        # Decode route geometry to GeoJSON
        geometry_encoded = route.get("geometry", "")
        if geometry_encoded:
            decoded_coords = _decode_osrm_geometry(geometry_encoded)
        else:
            decoded_coords = [
                [c[1], c[0]] for c in all_coords
            ]

        route_geojson = {
            "type": "Feature",
            "geometry": {
                "type": "LineString",
                "coordinates": decoded_coords,
            },
            "properties": {
                "distance_km": total_distance_km,
                "duration_min": estimated_duration_min,
                "source": "osrm",
            },
        }

        # Build waypoints list
        waypoints = [
            {
                "latitude": start_coords[0],
                "longitude": start_coords[1],
                "h3_index": None,
                "order": 0,
            }
        ]
        for i, coord in enumerate(ordered_coords, start=1):
            waypoints.append(
                {
                    "latitude": coord[0],
                    "longitude": coord[1],
                    "h3_index": None,
                    "order": i,
                }
            )

        return {
            "total_distance_km": total_distance_km,
            "estimated_duration_min": estimated_duration_min,
            "waypoints": waypoints,
            "route_geojson": route_geojson,
            "territories_on_route": len(ordered_coords),
        }

    # ── Convenience: H3 index → centroid ───────────────────────────────

    @staticmethod
    def h3_indices_to_centroids(
        h3_indices: List[str],
    ) -> List[Tuple[float, float]]:
        """Convert a list of H3 indices to their centroids as (lat, lng)."""
        centroids: List[Tuple[float, float]] = []
        for idx in h3_indices:
            if h3.is_valid_cell(idx):
                centroids.append(_h3_to_centroid(idx))
            else:
                logger.warning("Skipping invalid H3 index: %s", idx)
        return centroids
