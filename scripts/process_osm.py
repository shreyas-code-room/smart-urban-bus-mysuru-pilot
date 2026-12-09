"""
Process raw Mysuru OSM + OSRM data into normalized JSON/GeoJSON datasets for seeding PostGIS/SQLite
and driving the GPS & Traffic Simulators.

Usage:
  python scripts/process_osm.py
"""
from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

ROOT_DIR = Path(__file__).resolve().parents[1]
RAW_INPUT = ROOT_DIR / "data" / "osm" / "mysuru_pilot_raw.json"
ROUTES_OUT = ROOT_DIR / "data" / "routes" / "mysuru_routes.json"
STOPS_OUT = ROOT_DIR / "data" / "stops" / "mysuru_stops.json"
SEGMENTS_OUT = ROOT_DIR / "data" / "osm" / "mysuru_road_segments.json"
PILOT_SUMMARY_OUT = ROOT_DIR / "data" / "osm" / "mysuru_pilot.json"


def haversine_m(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371000.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.atan2(math.sqrt(a), math.sqrt(1 - a))


def cumulative_distances(coords: list[list[float]]) -> list[float]:
    dists = [0.0]
    for i in range(1, len(coords)):
        lon1, lat1 = coords[i - 1]
        lon2, lat2 = coords[i]
        dists.append(dists[-1] + haversine_m(lat1, lon1, lat2, lon2))
    return dists


def nearest_distance_along_line(lat: float, lon: float, coords: list[list[float]], cum_dists: list[float]) -> tuple[float, float, list[float]]:
    best_dist = float("inf")
    best_along = 0.0
    best_pt = coords[0]
    for idx, (clon, clat) in enumerate(coords):
        d = haversine_m(lat, lon, clat, clon)
        if d < best_dist:
            best_dist = d
            best_along = cum_dists[idx]
            best_pt = [clon, clat]
    return best_dist, best_along, best_pt


def slug_stop_code(name: str, existing: dict[str, str]) -> str:
    clean = "".join(ch for ch in name.upper() if ch.isalnum())[:6]
    base = f"MYS-{clean or 'STOP'}"
    code = base
    n = 2
    while code in existing.values():
        code = f"{base[:7]}{n}"
        n += 1
    return code


def main() -> None:
    if not RAW_INPUT.exists():
        raise FileNotFoundError(f"Missing {RAW_INPUT}. Run scripts/download_osm.py first.")

    raw = json.loads(RAW_INPUT.read_text(encoding="utf-8"))
    elements = raw.get("overpass", {}).get("elements", [])

    nodes: dict[int, tuple[float, float, dict[str, Any]]] = {}
    osm_bus_stops: list[dict[str, Any]] = []
    osm_ways: list[dict[str, Any]] = []

    for el in elements:
        if el["type"] == "node":
            tags = el.get("tags", {})
            nodes[el["id"]] = (el["lat"], el["lon"], tags)
            if tags.get("highway") == "bus_stop" or tags.get("public_transport") == "platform":
                osm_bus_stops.append(
                    {
                        "osm_id": el["id"],
                        "name": tags.get("name") or tags.get("ref") or f"OSM Bus Stop {el['id']}",
                        "lat": el["lat"],
                        "lon": el["lon"],
                        "tags": tags,
                    }
                )
        elif el["type"] == "way":
            osm_ways.append(el)

    stops_by_key: dict[str, dict[str, Any]] = {}
    stop_codes_map: dict[str, str] = {}
    routes_processed: list[dict[str, Any]] = []
    segments_processed: list[dict[str, Any]] = []

    # Build curated routes with real OSRM geometries and route-aligned stops
    for r in raw["osrm_routes"]:
        coords: list[list[float]] = r["geometry"]["coordinates"]
        cum_dists = cumulative_distances(coords)
        total_dist_m = cum_dists[-1]
        # Urban bus baseline speed ~ 24 km/h + dwell times
        route_stops_out: list[dict[str, Any]] = []

        for seq, wp in enumerate(r["waypoints"], start=1):
            # Snap to nearest actual OSM bus stop within 250m if named/available, else anchor to OSRM road point
            snapped_osm = None
            min_osm_d = 250.0
            for ost in osm_bus_stops:
                d = haversine_m(wp["lat"], wp["lon"], ost["lat"], ost["lon"])
                if d < min_osm_d:
                    min_osm_d = d
                    snapped_osm = ost

            _, along_m, road_pt = nearest_distance_along_line(wp["lat"], wp["lon"], coords, cum_dists)
            stop_lat = road_pt[1]
            stop_lon = road_pt[0]
            key = f"{round(stop_lat, 4)}:{round(stop_lon, 4)}:{wp['name']}"

            if key not in stops_by_key:
                # Reuse existing stop if within 90m (e.g., City Bus Stand shared hub)
                matched_key = None
                for k, existing_stop in stops_by_key.items():
                    if haversine_m(stop_lat, stop_lon, existing_stop["latitude"], existing_stop["longitude"]) < 90.0:
                        matched_key = k
                        break
                if matched_key:
                    key = matched_key
                else:
                    code = slug_stop_code(wp["name"], stop_codes_map)
                    stop_codes_map[key] = code
                    stops_by_key[key] = {
                        "stop_code": code,
                        "stop_name": wp["name"],
                        "latitude": round(stop_lat, 6),
                        "longitude": round(stop_lon, 6),
                        "landmark": wp.get("landmark"),
                        "source_type": "OSM" if snapped_osm else "MANUAL_DEMO_DATA",
                        "verification_status": (
                            f"VERIFIED_OSM_NODE_{snapped_osm['osm_id']}" if snapped_osm else "CURATED_OSRM_ROAD_ANCHOR"
                        ),
                        "is_active": True,
                    }

            stop_rec = stops_by_key[key]
            route_stops_out.append(
                {
                    "stop_code": stop_rec["stop_code"],
                    "stop_name": stop_rec["stop_name"],
                    "stop_sequence": seq,
                    "dwell_time_seconds": 30 if seq in (1, len(r["waypoints"])) else 20,
                    "distance_from_start_m": round(along_m, 1),
                }
            )

        # Ensure monotonically non-decreasing distance_from_start_m
        for idx in range(1, len(route_stops_out)):
            if route_stops_out[idx]["distance_from_start_m"] < route_stops_out[idx - 1]["distance_from_start_m"]:
                route_stops_out[idx]["distance_from_start_m"] = route_stops_out[idx - 1]["distance_from_start_m"] + 250.0

        # Slice each route into named road segments between consecutive stops for traffic simulation
        for idx in range(len(route_stops_out) - 1):
            s_a = route_stops_out[idx]
            s_b = route_stops_out[idx + 1]
            d_start = s_a["distance_from_start_m"]
            d_end = s_b["distance_from_start_m"]
            seg_coords = [
                coords[i]
                for i in range(len(coords))
                if d_start - 50 <= cum_dists[i] <= d_end + 50
            ]
            if len(seg_coords) < 2:
                seg_coords = [
                    [stops_by_key[next(k for k, v in stops_by_key.items() if v["stop_code"] == s_a["stop_code"])]["longitude"],
                     stops_by_key[next(k for k, v in stops_by_key.items() if v["stop_code"] == s_a["stop_code"])]["latitude"]],
                    [stops_by_key[next(k for k, v in stops_by_key.items() if v["stop_code"] == s_b["stop_code"])]["longitude"],
                     stops_by_key[next(k for k, v in stops_by_key.items() if v["stop_code"] == s_b["stop_code"])]["latitude"]],
                ]
            seg_id = f"{r['route_code']}-SEG-{idx + 1}"
            segments_processed.append(
                {
                    "id": seg_id,
                    "route_code": r["route_code"],
                    "osm_way_id": None,
                    "road_name": f"{s_a['stop_name']} → {s_b['stop_name']}",
                    "road_type": "urban_bus_corridor",
                    "baseline_speed_kmh": 26.0,
                    "start_distance_m": d_start,
                    "end_distance_m": d_end,
                    "source_type": "OSM",
                    "geometry_geojson": {
                        "type": "LineString",
                        "coordinates": seg_coords,
                    },
                }
            )

        # Also extract real OSM major road ways for background road layer
        est_bus_duration_s = int(round(total_dist_m / (24.0 / 3.6) + sum(rs["dwell_time_seconds"] for rs in route_stops_out)))
        routes_processed.append(
            {
                "route_code": r["route_code"],
                "route_name": r["route_name"],
                "direction": r["direction"],
                "total_distance": round(total_dist_m, 1),
                "estimated_duration": est_bus_duration_s,
                "source_type": "OSM",
                "verification_status": "CURATED_DEMO_OSRM_VERIFIED",
                "is_active": True,
                "route_geojson": r["geometry"],
                "stops": route_stops_out,
            }
        )

    # Include top 40 named OSM arterial segments in Mysuru for context
    added_osm_ways = 0
    for way in osm_ways:
        tags = way.get("tags", {})
        if not tags.get("name"):
            continue
        way_coords = [[nodes[nid][1], nodes[nid][0]] for nid in way.get("nodes", []) if nid in nodes]
        if len(way_coords) < 2:
            continue
        segments_processed.append(
            {
                "id": f"OSM-WAY-{way['id']}",
                "route_code": None,
                "osm_way_id": str(way["id"]),
                "road_name": tags["name"],
                "road_type": tags.get("highway", "primary"),
                "baseline_speed_kmh": 30.0 if tags.get("highway") in ("trunk", "primary") else 24.0,
                "source_type": "OSM",
                "geometry_geojson": {"type": "LineString", "coordinates": way_coords},
            }
        )
        added_osm_ways += 1
        if added_osm_ways >= 40:
            break

    ROUTES_OUT.parent.mkdir(parents=True, exist_ok=True)
    STOPS_OUT.parent.mkdir(parents=True, exist_ok=True)
    SEGMENTS_OUT.parent.mkdir(parents=True, exist_ok=True)

    ROUTES_OUT.write_text(json.dumps(routes_processed, indent=2), encoding="utf-8")
    STOPS_OUT.write_text(json.dumps(list(stops_by_key.values()), indent=2), encoding="utf-8")
    SEGMENTS_OUT.write_text(json.dumps(segments_processed, indent=2), encoding="utf-8")

    summary = {
        "attribution": raw.get("attribution"),
        "acquired_at": raw.get("acquired_at"),
        "bbox": raw.get("bbox"),
        "osm_bus_stops_found": len(osm_bus_stops),
        "osm_major_ways_found": len(osm_ways),
        "routes_count": len(routes_processed),
        "curated_stops_count": len(stops_by_key),
        "road_segments_count": len(segments_processed),
    }
    PILOT_SUMMARY_OUT.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(f"Processed {len(routes_processed)} routes, {len(stops_by_key)} stops, {len(segments_processed)} road segments.")


if __name__ == "__main__":
    main()
