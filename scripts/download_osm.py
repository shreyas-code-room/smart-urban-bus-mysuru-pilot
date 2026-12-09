"""
Download OpenStreetMap road & bus-stop data and OSRM route geometries for the Mysuru Pilot area.

Bounding Box (Mysuru Pilot):
  South: 12.275, West: 76.585, North: 12.380, East: 76.685
Covers: City Bus Stand, K.R. Circle, Railway Station, Hunsur Road, Vijayanagar,
        KRS Road, Metagalli, Hebbal, and Infosys Campus Mysuru.

Usage:
  python scripts/download_osm.py
"""
from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import httpx

try:
    import truststore
    truststore.inject_into_ssl()
except ImportError:
    pass

ROOT_DIR = Path(__file__).resolve().parents[1]
RAW_OUTPUT = ROOT_DIR / "data" / "osm" / "mysuru_pilot_raw.json"

MYSURU_BBOX = (12.275, 76.585, 12.380, 76.685)  # south, west, north, east

CORRIDOR_DEFS = [
    {
        "route_code": "MY-R01",
        "route_name": "City Bus Stand → Hebbal (Demo Corridor)",
        "direction": "OUTBOUND",
        "waypoints": [
            {"name": "Mysuru City Bus Stand", "lat": 12.30799, "lon": 76.65363, "landmark": "KSRTC City Bus Stand"},
            {"name": "Fountain Circle / Irwin Rd", "lat": 12.31560, "lon": 76.65720, "landmark": "Fountain Circle"},
            {"name": "Bannimantap", "lat": 12.32670, "lon": 76.65450, "landmark": "Bannimantap Bus Depot Area"},
            {"name": "Metagalli Junction", "lat": 12.34220, "lon": 76.63780, "landmark": "KRS Road Metagalli"},
            {"name": "Hebbal Circle", "lat": 12.34997, "lon": 76.62500, "landmark": "Hebbal Layout"},
        ],
    },
    {
        "route_code": "MY-R02",
        "route_name": "City Bus Stand → Vijayanagar (Demo Corridor)",
        "direction": "OUTBOUND",
        "waypoints": [
            {"name": "Mysuru City Bus Stand", "lat": 12.30799, "lon": 76.65363, "landmark": "KSRTC City Bus Stand"},
            {"name": "K.R. Circle", "lat": 12.30820, "lon": 76.65180, "landmark": "Krishnaraja Circle"},
            {"name": "DC Office / Crawford Hall", "lat": 12.30890, "lon": 76.64100, "landmark": "Mysuru DC Office"},
            {"name": "Paduvarahalli (Hunsur Rd)", "lat": 12.31680, "lon": 76.62950, "landmark": "Hunsur Road"},
            {"name": "Vijayanagar Water Tank", "lat": 12.32923, "lon": 76.61354, "landmark": "Vijayanagar Water Tank Junction"},
            {"name": "Vijayanagar 2nd Stage", "lat": 12.32813, "lon": 76.61063, "landmark": "Vijayanagar Bus Terminus Area"},
        ],
    },
    {
        "route_code": "MY-R03",
        "route_name": "City Bus Stand → Infosys Campus Mysuru (Demo Corridor)",
        "direction": "OUTBOUND",
        "waypoints": [
            {"name": "Mysuru City Bus Stand", "lat": 12.30799, "lon": 76.65363, "landmark": "KSRTC City Bus Stand"},
            {"name": "Mysuru Railway Station", "lat": 12.31250, "lon": 76.64620, "landmark": "Mysuru Junction"},
            {"name": "Vontikoppal / KRS Rd", "lat": 12.32380, "lon": 76.63350, "landmark": "Vontikoppal Temple Junction"},
            {"name": "PKTB Sanatorium / KRS Rd", "lat": 12.34180, "lon": 76.62750, "landmark": "KRS Road Corridor"},
            {"name": "Hebbal Industrial Estate", "lat": 12.35680, "lon": 76.61120, "landmark": "Hebbal Industrial Area"},
            {"name": "Infosys Campus Mysuru", "lat": 12.36342, "lon": 76.59788, "landmark": "Infosys Global Education Center"},
        ],
    },
]


def fetch_overpass_data(client: httpx.Client) -> dict[str, Any]:
    s, w, n, e = MYSURU_BBOX
    query = f"""
    [out:json][timeout:45];
    (
      node["highway"="bus_stop"]({s},{w},{n},{e});
      node["public_transport"="platform"]["bus"="yes"]({s},{w},{n},{e});
      way["highway"~"^(trunk|primary|secondary)$"]({s},{w},{n},{e});
    );
    out body;
    >;
    out skel qt;
    """
    resp = client.post(
        "https://overpass-api.de/api/interpreter",
        data={"data": query},
        timeout=60.0,
    )
    resp.raise_for_status()
    return resp.json()


def fetch_osrm_route(client: httpx.Client, osrm_base: str, waypoints: list[dict[str, Any]]) -> dict[str, Any]:
    coords = ";".join(f"{wp['lon']},{wp['lat']}" for wp in waypoints)
    url = f"{osrm_base.rstrip('/')}/route/v1/driving/{coords}"
    resp = client.get(
        url,
        params={"overview": "full", "geometries": "geojson", "steps": "true"},
        timeout=30.0,
    )
    resp.raise_for_status()
    payload = resp.json()
    if payload.get("code") != "Ok" or not payload.get("routes"):
        raise RuntimeError(f"OSRM error: {payload}")
    return payload["routes"][0]


def main() -> None:
    RAW_OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    osrm_base = os.getenv("OSRM_BASE_URL", "").strip()
    if not osrm_base or "localhost" in osrm_base:
        # Try local OSRM first; fall back to public OSRM demo server for route geometry acquisition
        osrm_candidates = [osrm_base] if osrm_base else []
        osrm_candidates.append("https://router.project-osrm.org")
    else:
        osrm_candidates = [osrm_base, "https://router.project-osrm.org"]

    result: dict[str, Any] = {
        "acquired_at": datetime.now(timezone.utc).isoformat(),
        "bbox": {"south": MYSURU_BBOX[0], "west": MYSURU_BBOX[1], "north": MYSURU_BBOX[2], "east": MYSURU_BBOX[3]},
        "attribution": "© OpenStreetMap contributors (ODbL)",
        "overpass": None,
        "osrm_routes": [],
    }

    with httpx.Client(headers={"User-Agent": "SmartUrbanBus-MysuruPilot/1.0"}) as client:
        print("Fetching Mysuru OSM data from Overpass API...")
        result["overpass"] = fetch_overpass_data(client)
        print(f"Fetched {len(result['overpass'].get('elements', []))} OSM elements.")

        active_osrm = None
        for candidate in osrm_candidates:
            try:
                test = client.get(f"{candidate.rstrip('/')}/route/v1/driving/76.65363,12.30799;76.62500,12.34997", timeout=8.0)
                if test.status_code == 200:
                    active_osrm = candidate
                    break
            except Exception:
                continue

        if not active_osrm:
            raise RuntimeError("No reachable OSRM endpoint found (local or public).")

        print(f"Fetching verified road geometries via OSRM ({active_osrm})...")
        for corridor in CORRIDOR_DEFS:
            route = fetch_osrm_route(client, active_osrm, corridor["waypoints"])
            result["osrm_routes"].append(
                {
                    "route_code": corridor["route_code"],
                    "route_name": corridor["route_name"],
                    "direction": corridor["direction"],
                    "waypoints": corridor["waypoints"],
                    "osrm_source": active_osrm,
                    "distance_m": route["distance"],
                    "duration_s": route["duration"],
                    "geometry": route["geometry"],
                    "legs": route.get("legs", []),
                }
            )
            print(
                f"  {corridor['route_code']}: {route['distance']/1000:.2f} km, "
                f"{len(route['geometry']['coordinates'])} geometry points"
            )

    RAW_OUTPUT.write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(f"Saved raw Mysuru geospatial data to {RAW_OUTPUT}")


if __name__ == "__main__":
    main()
