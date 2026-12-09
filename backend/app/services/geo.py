"""Geospatial distance, polyline interpolation, and geometry intersection helpers."""
from __future__ import annotations

import math
from typing import Any


def haversine_m(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    radius = 6371000.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2.0 * radius * math.atan2(math.sqrt(a), math.sqrt(1.0 - a))


def bearing_degrees(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dl = math.radians(lon2 - lon1)
    y = math.sin(dl) * math.cos(p2)
    x = math.cos(p1) * math.sin(p2) - math.sin(p1) * math.cos(p2) * math.cos(dl)
    deg = (math.degrees(math.atan2(y, x)) + 360.0) % 360.0
    return round(deg, 2)


def polyline_cumulative_distances(coords: list[list[float]]) -> list[float]:
    dists = [0.0]
    for i in range(1, len(coords)):
        lon1, lat1 = coords[i - 1]
        lon2, lat2 = coords[i]
        dists.append(dists[-1] + haversine_m(lat1, lon1, lat2, lon2))
    return dists


def interpolate_along_polyline(coords: list[list[float]], target_distance_m: float) -> tuple[float, float, float]:
    """
    Returns (latitude, longitude, heading_deg) at `target_distance_m` along a GeoJSON LineString.
    """
    if not coords:
        return (12.30799, 76.65363, 0.0)
    if len(coords) == 1:
        return (coords[0][1], coords[0][0], 0.0)

    cum = polyline_cumulative_distances(coords)
    total = cum[-1]
    if total <= 0.0:
        return (coords[0][1], coords[0][0], 0.0)

    d = max(0.0, min(target_distance_m, total))
    for i in range(1, len(coords)):
        if d <= cum[i] or i == len(coords) - 1:
            seg_start = cum[i - 1]
            seg_end = cum[i]
            seg_len = max(seg_end - seg_start, 1e-6)
            frac = max(0.0, min(1.0, (d - seg_start) / seg_len))
            lon1, lat1 = coords[i - 1]
            lon2, lat2 = coords[i]
            lat = lat1 + frac * (lat2 - lat1)
            lon = lon1 + frac * (lon2 - lon1)
            hdg = bearing_degrees(lat1, lon1, lat2, lon2)
            return (round(lat, 6), round(lon, 6), hdg)

    lon1, lat1 = coords[-2]
    lon2, lat2 = coords[-1]
    return (round(lat2, 6), round(lon2, 6), bearing_degrees(lat1, lon1, lat2, lon2))


def project_point_onto_polyline(lat: float, lon: float, coords: list[list[float]]) -> tuple[float, float]:
    """
    Returns (distance_along_route_m, cross_track_distance_m) for a GPS point projected onto polyline vertices/segments.
    """
    if not coords:
        return (0.0, 0.0)
    cum = polyline_cumulative_distances(coords)
    best_cross = float("inf")
    best_along = 0.0

    for i in range(len(coords) - 1):
        lon1, lat1 = coords[i]
        lon2, lat2 = coords[i + 1]
        # Local flat approximation around Mysuru (~12.3 deg N) for fast segment projection
        cos_lat = math.cos(math.radians(lat1))
        ax, ay = lon1 * cos_lat, lat1
        bx, by = lon2 * cos_lat, lat2
        px, py = lon * cos_lat, lat
        abx, aby = bx - ax, by - ay
        ab_len2 = abx * abx + aby * aby
        if ab_len2 <= 1e-14:
            t = 0.0
        else:
            t = max(0.0, min(1.0, ((px - ax) * abx + (py - ay) * aby) / ab_len2))
        proj_lon = lon1 + t * (lon2 - lon1)
        proj_lat = lat1 + t * (lat2 - lat1)
        cross = haversine_m(lat, lon, proj_lat, proj_lon)
        if cross < best_cross:
            best_cross = cross
            seg_len = cum[i + 1] - cum[i]
            best_along = cum[i] + t * seg_len

    return (round(best_along, 2), round(best_cross, 2))


def geometries_intersect_or_near(
    route_geojson: dict[str, Any],
    segment_geojson: dict[str, Any],
    threshold_m: float = 120.0,
) -> bool:
    """Checks if a route LineString passes within `threshold_m` of a traffic segment LineString."""
    r_coords = route_geojson.get("coordinates", [])
    s_coords = segment_geojson.get("coordinates", [])
    if not r_coords or not s_coords:
        return False

    # Sample every few vertices of segment against route vertices for fast accurate check
    step = max(1, len(s_coords) // 12)
    r_step = max(1, len(r_coords) // 40)
    for slon, slat in s_coords[::step]:
        for rlon, rlat in r_coords[::r_step]:
            if haversine_m(slat, slon, rlat, rlon) <= threshold_m:
                return True
    return False
