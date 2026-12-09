"""
Structured Transit Dataset Importer (`scripts/import_routes.py`).
Supports importing verified Mysuru stops, routes, and fleet assignments from JSON
while enforcing explicit `source_type` and `verification_status` provenance on every record.

Usage:
  python scripts/import_routes.py --stops data/stops/mysuru_stops.json --routes data/routes/mysuru_routes.json
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[1]
BACKEND_DIR = ROOT_DIR / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from sqlalchemy import select

from app.database.session import Base, SessionLocal, engine
from app.models.domain import Bus, BusAssignment, BusStop, Route, RouteStop

ALLOWED_SOURCES = {
    "OSM",
    "OFFICIAL_TRANSIT",
    "MANUAL_DEMO_DATA",
    "OPERATOR_REPORTED",
}


def import_transit_data(
    stops_path: Path | None = None,
    routes_path: Path | None = None,
    fleet_path: Path | None = None,
    default_source: str = "MANUAL_DEMO_DATA",
    default_verification: str = "UNVERIFIED_IMPORT",
) -> dict[str, int]:
    if default_source not in ALLOWED_SOURCES:
        raise ValueError(f"default_source must be one of {ALLOWED_SOURCES}")

    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    counts = {"stops_upserted": 0, "routes_upserted": 0, "buses_upserted": 0}
    try:
        stops_by_code: dict[str, BusStop] = {
            s.stop_code: s for s in db.scalars(select(BusStop)).all()
        }

        if stops_path and stops_path.exists():
            stops_data = json.loads(stops_path.read_text(encoding="utf-8"))
            for s in stops_data:
                src = s.get("source_type") or default_source
                ver = s.get("verification_status") or default_verification
                stop = stops_by_code.get(s["stop_code"])
                if not stop:
                    stop = BusStop(
                        stop_code=s["stop_code"],
                        stop_name=s["stop_name"],
                        latitude=float(s["latitude"]),
                        longitude=float(s["longitude"]),
                        landmark=s.get("landmark"),
                        source_type=src,
                        verification_status=ver,
                        is_active=bool(s.get("is_active", True)),
                    )
                    db.add(stop)
                    db.flush()
                    stops_by_code[stop.stop_code] = stop
                else:
                    stop.stop_name = s["stop_name"]
                    stop.latitude = float(s["latitude"])
                    stop.longitude = float(s["longitude"])
                    stop.source_type = src
                    stop.verification_status = ver
                counts["stops_upserted"] += 1

        routes_by_code: dict[str, Route] = {
            r.route_code: r for r in db.scalars(select(Route)).all()
        }

        if routes_path and routes_path.exists():
            routes_data = json.loads(routes_path.read_text(encoding="utf-8"))
            for r in routes_data:
                src = r.get("source_type") or default_source
                ver = r.get("verification_status") or default_verification
                route = routes_by_code.get(r["route_code"])
                if not route:
                    route = Route(
                        route_code=r["route_code"],
                        route_name=r["route_name"],
                        direction=r.get("direction", "OUTBOUND"),
                        route_geojson=r["route_geojson"],
                        total_distance=float(r["total_distance"]),
                        estimated_duration=int(r["estimated_duration"]),
                        source_type=src,
                        verification_status=ver,
                        is_active=bool(r.get("is_active", True)),
                    )
                    db.add(route)
                    db.flush()
                    routes_by_code[route.route_code] = route
                else:
                    route.route_name = r["route_name"]
                    route.route_geojson = r["route_geojson"]
                    route.total_distance = float(r["total_distance"])
                    route.estimated_duration = int(r["estimated_duration"])
                    route.source_type = src
                    route.verification_status = ver

                if "stops" in r:
                    for existing_rs in list(route.route_stops):
                        db.delete(existing_rs)
                    db.flush()
                    for rs in r["stops"]:
                        stop = stops_by_code.get(rs["stop_code"])
                        if not stop:
                            raise ValueError(f"Unknown stop_code {rs['stop_code']} in route {r['route_code']}")
                        db.add(
                            RouteStop(
                                route_id=route.id,
                                stop_id=stop.id,
                                stop_sequence=int(rs["stop_sequence"]),
                                dwell_time_seconds=int(rs.get("dwell_time_seconds", 20)),
                                distance_from_start_m=float(rs.get("distance_from_start_m", 0.0)),
                            )
                        )
                counts["routes_upserted"] += 1

        if fleet_path and fleet_path.exists():
            fleet_data = json.loads(fleet_path.read_text(encoding="utf-8"))
            for b in fleet_data:
                route = routes_by_code.get(b.get("route_code", ""))
                bus = db.scalars(select(Bus).where(Bus.bus_code == b["bus_code"])).first()
                data_mode = b.get("data_mode") or default_source
                if not bus:
                    bus = Bus(
                        bus_code=b["bus_code"],
                        display_name=b.get("display_name", b["bus_code"]),
                        vehicle_type=b.get("vehicle_type", "Urban Transit Bus"),
                        assigned_route_id=route.id if route else None,
                        operational_status=b.get("operational_status", "IDLE"),
                        data_mode=data_mode,
                    )
                    db.add(bus)
                    db.flush()
                    if route:
                        db.add(BusAssignment(bus_id=bus.id, route_id=route.id))
                counts["buses_upserted"] += 1

        db.commit()
    finally:
        db.close()
    return counts


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Import verified Mysuru transit datasets")
    parser.add_argument("--stops", type=Path, default=None)
    parser.add_argument("--routes", type=Path, default=None)
    parser.add_argument("--fleet", type=Path, default=None)
    parser.add_argument("--source-type", default="MANUAL_DEMO_DATA", choices=sorted(ALLOWED_SOURCES))
    parser.add_argument("--verification-status", default="CURATED_DEMO")
    args = parser.parse_args()

    res = import_transit_data(
        stops_path=args.stops,
        routes_path=args.routes,
        fleet_path=args.fleet,
        default_source=args.source_type,
        default_verification=args.verification_status,
    )
    print("Import complete:", res)
