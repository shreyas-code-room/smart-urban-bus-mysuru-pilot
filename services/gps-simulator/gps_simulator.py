"""
Standalone GPS Simulator Service (`services/gps-simulator/gps_simulator.py`).
Generates realistic distance-interpolated GPS telemetry along Mysuru OSRM road geometries
and submits telemetry payloads to the FastAPI backend (`POST /api/telemetry/gps`).
"""
from __future__ import annotations

import math
import os
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

import httpx


def haversine_m(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371000.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2.0 * r * math.atan2(math.sqrt(a), math.sqrt(1.0 - a))


def bearing_deg(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dl = math.radians(lon2 - lon1)
    y = math.sin(dl) * math.cos(p2)
    x = math.cos(p1) * math.sin(p2) - math.sin(p1) * math.cos(p2) * math.cos(dl)
    return (math.degrees(math.atan2(y, x)) + 360.0) % 360.0


def interpolate_route(coords: list[list[float]], distance_m: float) -> tuple[float, float, float]:
    cum = [0.0]
    for i in range(1, len(coords)):
        cum.append(cum[-1] + haversine_m(coords[i - 1][1], coords[i - 1][0], coords[i][1], coords[i][0]))
    d = max(0.0, min(distance_m, cum[-1]))
    for i in range(1, len(coords)):
        if d <= cum[i] or i == len(coords) - 1:
            span = max(cum[i] - cum[i - 1], 1e-6)
            frac = max(0.0, min(1.0, (d - cum[i - 1]) / span))
            lat = coords[i - 1][1] + frac * (coords[i][1] - coords[i - 1][1])
            lon = coords[i - 1][0] + frac * (coords[i][0] - coords[i - 1][0])
            hdg = bearing_deg(coords[i - 1][1], coords[i - 1][0], coords[i][1], coords[i][0])
            return round(lat, 6), round(lon, 6), round(hdg, 2)
    return coords[0][1], coords[0][0], 0.0


@dataclass
class BusRunnerState:
    bus_code: str
    route_code: str
    coords: list[list[float]]
    total_distance_m: float
    stops: list[dict[str, Any]]
    distance_m: float = 0.0
    direction: int = 1
    dwell_remaining_s: float = 0.0


def run_simulator_loop() -> None:
    api_base = os.getenv("API_BASE_URL", "http://localhost:8000").rstrip("/")
    interval = float(os.getenv("GPS_UPDATE_INTERVAL", "3"))
    speed_mult = float(os.getenv("SIMULATION_SPEED", "1.0"))

    with httpx.Client(timeout=10.0) as client:
        # Wait for backend health
        for _ in range(30):
            try:
                if client.get(f"{api_base}/health").status_code == 200:
                    break
            except Exception:
                time.sleep(2)

        routes = {r["route_code"]: r for r in client.get(f"{api_base}/api/routes").json()}
        buses = client.get(f"{api_base}/api/buses").json()

        runners: list[BusRunnerState] = []
        for idx, b in enumerate(buses):
            rcode = b.get("route_code")
            if not rcode or rcode not in routes:
                continue
            r = routes[rcode]
            coords = r["route_geojson"]["coordinates"]
            total_d = r["total_distance"]
            runners.append(
                BusRunnerState(
                    bus_code=b["bus_code"],
                    route_code=rcode,
                    coords=coords,
                    total_distance_m=total_d,
                    stops=r.get("stops", []),
                    distance_m=total_d * ((idx * 0.17) % 0.8),
                )
            )

        while True:
            sim_state = client.get(f"{api_base}/api/simulations/status").json()
            if sim_state["status"] == "RUNNING":
                speed_mult = sim_state.get("speed_multiplier", speed_mult)
                events = client.get(f"{api_base}/api/traffic/events", params={"active_only": True}).json()
                disconnected = set(sim_state.get("gps_disconnected_buses", []))

                for st in runners:
                    if st.bus_code in disconnected:
                        continue
                    bus_sev = "NORMAL"
                    for ev in events:
                        if st.bus_code in ev.get("affected_buses", []):
                            bus_sev = ev["severity"]
                    if st.dwell_remaining_s > 0:
                        st.dwell_remaining_s = max(0.0, st.dwell_remaining_s - interval * speed_mult)
                        spd = 0.0
                    elif bus_sev == "BLOCKED":
                        spd = 0.0
                    else:
                        spd = 8.0 if bus_sev == "HEAVY" else 15.0 if bus_sev == "MODERATE" else 26.0
                        st.distance_m += (spd / 3.6) * interval * speed_mult * st.direction
                        if st.distance_m >= st.total_distance_m:
                            st.distance_m = st.total_distance_m
                            st.direction = -1
                        elif st.distance_m <= 0.0:
                            st.distance_m = 0.0
                            st.direction = 1
                    lat, lon, hdg = interpolate_route(st.coords, st.distance_m)
                    payload = {
                        "bus_id": st.bus_code,
                        "route_id": st.route_code,
                        "latitude": lat,
                        "longitude": lon,
                        "speed_kmh": spd,
                        "heading": hdg if st.direction > 0 else (hdg + 180.0) % 360.0,
                        "timestamp": datetime.now(timezone.utc).isoformat(),
                        "source_type": "SIMULATED_GPS",
                        "simulation_flag": True,
                    }
                    client.post(f"{api_base}/api/telemetry/gps", json=payload)
            time.sleep(interval)


if __name__ == "__main__":
    run_simulator_loop()
