"""
Seed PostgreSQL/PostGIS or SQLite database with curated Mysuru OSM routes, stops,
road segments, demo fleet (MY-101..MY-105), demo accounts, and conference scenarios.

Usage:
  python scripts/seed_database.py
"""
from __future__ import annotations

import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[1]
BACKEND_DIR = ROOT_DIR / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from sqlalchemy import select

from app.core.config import get_settings
from app.core.security import hash_password
from app.database.session import Base, SessionLocal, engine
from app.models.domain import (
    Bus,
    BusAssignment,
    BusStop,
    LiveBusStatus,
    RoadSegment,
    Route,
    RouteStop,
    SimulationScenario,
    User,
    UserSubscription,
)
from app.models.subsystems import (
    BusBatteryStatus,
    ChargingZone,
    Junction,
    TrafficSignal,
)
from app.services.eta_service import compute_bus_etas
from app.services.geo import interpolate_along_polyline, polyline_cumulative_distances

DEMO_BUSES = [
    ("MY-101", "Mysuru Electric Pilot 101", "MY-R01", 0.10),
    ("MY-102", "Mysuru Electric Pilot 102", "MY-R02", 0.28),
    ("MY-103", "Mysuru Electric Pilot 103", "MY-R03", 0.15),
    ("MY-104", "Mysuru Electric Pilot 104", "MY-R01", 0.52),
    ("MY-105", "Mysuru Electric Pilot 105", "MY-R02", 0.65),
]

SCENARIO_DEFS = [
    ("SCENARIO_1_NORMAL", {"title": "Normal Bus Movement", "speed_multiplier": 1.0, "traffic": "NORMAL"}),
    ("SCENARIO_2_CONGESTION", {"title": "Traffic Congestion on MY-R02", "target_bus": "MY-102", "severity": "HEAVY"}),
    ("SCENARIO_3_BLOCKAGE", {"title": "Road Blockage & Diversion Alert", "target_bus": "MY-102", "severity": "BLOCKED"}),
    ("SCENARIO_4_RECOVERY", {"title": "Traffic Recovery & Updated ETA", "target_bus": "MY-102", "severity": "RECOVERY"}),
    ("SCENARIO_5_GPS_STALE", {"title": "GPS Disconnection & Stale Detection", "target_bus": "MY-103"}),
    ("SCENARIO_6_ADAS_SAFETY", {"title": "ADAS Pedestrian / Safety Alert", "target_bus": "MY-101"}),
    ("SCENARIO_7_V2I_PRIORITY", {"title": "V2I Transit Signal Priority", "target_bus": "MY-102"}),
    ("SCENARIO_8_EV_CHARGING", {"title": "Dynamic Opportunity EV Charging", "target_bus": "MY-103"}),
    ("SCENARIO_9_INTEGRATED_SMART_CORRIDOR", {"title": "Integrated Smart Corridor Simulation"}),
]

JUNCTION_DEFS = [
    ("JNC-01", "K.R. Circle RSU", 12.30820, 76.65180, "RSU-MYS-01", ["MY-R02"]),
    ("JNC-02", "Fountain Circle RSU", 12.31560, 76.65720, "RSU-MYS-02", ["MY-R01"]),
    ("JNC-03", "Metagalli Junction RSU", 12.34220, 76.63780, "RSU-MYS-03", ["MY-R01", "MY-R03"]),
    ("JNC-04", "Vijayanagar Water Tank RSU", 12.32923, 76.61354, "RSU-MYS-04", ["MY-R02"]),
]

CHARGING_ZONE_DEFS = [
    ("CZ-CBS-01", "City Bus Stand Opportunity Charger", "OPPORTUNITY_INDUCTIVE", 150.0, 12.30799, 76.65363, 180.0, "MY-R01"),
    ("CZ-HBL-01", "Hebbal Terminus Charger", "DEPOT_CONDUCTIVE", 240.0, 12.34997, 76.62500, 180.0, "MY-R01"),
    ("CZ-INF-01", "Infosys Campus EV Bay", "OPPORTUNITY_INDUCTIVE", 150.0, 12.36342, 76.59788, 180.0, "MY-R03"),
]


def seed() -> None:
    settings = get_settings()
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        # 1. Users (disable predictable default passwords in production)
        if settings.is_production:
            admin_email = os.getenv("SEED_ADMIN_EMAIL", "admin@mysurusmartbus.in").strip()
            admin_pw = os.getenv("SEED_ADMIN_PASSWORD", "").strip()
            demo_users: list[tuple[str, str, str, str]] = []
            if admin_pw:
                demo_users.append(("Mysuru Transit Admin", admin_email, admin_pw, "admin"))
            op_pw = os.getenv("SEED_OPERATOR_PASSWORD", "").strip()
            if op_pw:
                demo_users.append(
                    ("Mysuru Control Operator", os.getenv("SEED_OPERATOR_EMAIL", "operator@mysurusmartbus.in"), op_pw, "operator")
                )
            pass_pw = os.getenv("SEED_PASSENGER_PASSWORD", "").strip()
            if pass_pw:
                demo_users.append(
                    ("Demo Passenger", os.getenv("SEED_PASSENGER_EMAIL", "passenger@mysurusmartbus.in"), pass_pw, "passenger")
                )
            if not demo_users and not db.scalars(select(User).where(User.role == "admin")).first():
                raise RuntimeError(
                    "In APP_ENV=production, set SEED_ADMIN_PASSWORD before running seed_database.py for first-time admin provisioning."
                )
        else:
            demo_users = [
                ("Mysuru Transit Admin", "admin@mysurusmartbus.in", "Admin@123", "admin"),
                ("Mysuru Control Operator", "operator@mysurusmartbus.in", "Operator@123", "operator"),
                ("Demo Passenger", "passenger@mysurusmartbus.in", "Passenger@123", "passenger"),
            ]

        users_by_email: dict[str, User] = {}
        for name, email, pw, role in demo_users:
            user = db.scalars(select(User).where(User.email == email)).first()
            if not user:
                user = User(name=name, email=email, password_hash=hash_password(pw), role=role)
                db.add(user)
                db.flush()
            users_by_email[email] = user
            users_by_email[email] = user

        # 2. Stops
        stops_data = json.loads((ROOT_DIR / "data" / "stops" / "mysuru_stops.json").read_text(encoding="utf-8"))
        stops_by_code: dict[str, BusStop] = {}
        for s in stops_data:
            stop = db.scalars(select(BusStop).where(BusStop.stop_code == s["stop_code"])).first()
            if not stop:
                stop = BusStop(
                    stop_code=s["stop_code"],
                    stop_name=s["stop_name"],
                    latitude=s["latitude"],
                    longitude=s["longitude"],
                    landmark=s.get("landmark"),
                    source_type=s.get("source_type", "OSM"),
                    verification_status=s.get("verification_status", "CURATED_DEMO"),
                    is_active=True,
                )
                db.add(stop)
                db.flush()
            stops_by_code[stop.stop_code] = stop

        # 3. Routes + RouteStops
        routes_data = json.loads((ROOT_DIR / "data" / "routes" / "mysuru_routes.json").read_text(encoding="utf-8"))
        routes_by_code: dict[str, Route] = {}
        for r in routes_data:
            route = db.scalars(select(Route).where(Route.route_code == r["route_code"])).first()
            if not route:
                route = Route(
                    route_code=r["route_code"],
                    route_name=r["route_name"],
                    direction=r["direction"],
                    route_geojson=r["route_geojson"],
                    total_distance=r["total_distance"],
                    estimated_duration=r["estimated_duration"],
                    source_type=r.get("source_type", "OSM"),
                    verification_status=r.get("verification_status", "CURATED_DEMO_OSRM_VERIFIED"),
                    is_active=True,
                )
                db.add(route)
                db.flush()
                for rs in r["stops"]:
                    stop = stops_by_code[rs["stop_code"]]
                    db.add(
                        RouteStop(
                            route_id=route.id,
                            stop_id=stop.id,
                            stop_sequence=rs["stop_sequence"],
                            dwell_time_seconds=rs["dwell_time_seconds"],
                            distance_from_start_m=rs["distance_from_start_m"],
                        )
                    )
            routes_by_code[route.route_code] = route

        # 4. Road Segments
        segs_data = json.loads((ROOT_DIR / "data" / "osm" / "mysuru_road_segments.json").read_text(encoding="utf-8"))
        for seg in segs_data:
            existing = db.get(RoadSegment, seg["id"])
            if not existing:
                db.add(
                    RoadSegment(
                        id=seg["id"],
                        osm_way_id=seg.get("osm_way_id"),
                        geometry_geojson=seg["geometry_geojson"],
                        road_name=seg["road_name"],
                        road_type=seg.get("road_type", "primary"),
                        baseline_speed_kmh=seg.get("baseline_speed_kmh", 26.0),
                        source_type=seg.get("source_type", "OSM"),
                    )
                )

        db.flush()

        # 5. Demo Buses & Initial Live Positions
        now = datetime.now(timezone.utc)
        buses_by_code: dict[str, Bus] = {}
        for code, disp, rcode, frac in DEMO_BUSES:
            route = routes_by_code[rcode]
            bus = db.scalars(select(Bus).where(Bus.bus_code == code)).first()
            if not bus:
                bus = Bus(
                    bus_code=code,
                    display_name=disp,
                    vehicle_type="Electric Urban Bus (Demo)",
                    assigned_route_id=route.id,
                    operational_status="ACTIVE",
                    data_mode="SIMULATED_GPS",
                )
                db.add(bus)
                db.flush()
                db.add(BusAssignment(bus_id=bus.id, route_id=route.id))

            coords = route.route_geojson["coordinates"]
            cum = polyline_cumulative_distances(coords)
            lat, lon, hdg = interpolate_along_polyline(coords, cum[-1] * frac)
            live = bus.live_status
            if not live:
                live = LiveBusStatus(
                    bus_id=bus.id,
                    latitude=lat,
                    longitude=lon,
                    current_speed=26.0,
                    heading=hdg,
                    last_updated_at=now,
                    operational_status="ACTIVE",
                    traffic_status="NORMAL",
                    delay_seconds=0,
                    data_source="SIMULATED_GPS",
                    simulation_flag=True,
                )
                db.add(live)
                db.flush()
            compute_bus_etas(db, bus, live, now=now, persist=True)
            buses_by_code[code] = bus

        # 6. Sample Passenger Subscription on MY-R02 / MY-102
        passenger = users_by_email.get("passenger@mysurusmartbus.in") or db.scalars(
            select(User).where(User.role == "passenger")
        ).first()
        if passenger:
            existing_sub = db.scalars(
                select(UserSubscription).where(UserSubscription.user_id == passenger.id)
            ).first()
            if not existing_sub and "MY-R02" in routes_by_code:
                db.add(
                    UserSubscription(
                        user_id=passenger.id,
                        route_id=routes_by_code["MY-R02"].id,
                        bus_id=buses_by_code["MY-102"].id,
                    )
                )

        # 7. Conference Demo Scenarios
        admin_user = next(
            (u for u in users_by_email.values() if u.role == "admin"),
            db.scalars(select(User).where(User.role == "admin")).first(),
        )
        for s_name, cfg in SCENARIO_DEFS:
            if not db.scalars(select(SimulationScenario).where(SimulationScenario.scenario_name == s_name)).first():
                db.add(
                    SimulationScenario(
                        scenario_name=s_name,
                        scenario_configuration=cfg,
                        created_by=admin_user.id if admin_user else None,
                        status="READY",
                    )
                )

        # 8. V2I Junctions & Signals
        for jcode, jname, jlat, jlon, rsu_id, rcodes in JUNCTION_DEFS:
            j = db.scalars(select(Junction).where(Junction.junction_code == jcode)).first()
            if not j:
                j = Junction(
                    junction_code=jcode,
                    name=jname,
                    latitude=jlat,
                    longitude=jlon,
                    rsu_id=rsu_id,
                    route_codes=rcodes,
                )
                db.add(j)
                db.flush()
                db.add(TrafficSignal(junction_id=j.id, current_phase="GREEN_MAIN", phase_duration_s=30))

        # 9. EV Charging Zones & Initial Bus Battery States
        for zcode, zname, ctype, pkw, zlat, zlon, rad, rcode in CHARGING_ZONE_DEFS:
            if not db.scalars(select(ChargingZone).where(ChargingZone.zone_code == zcode)).first():
                db.add(
                    ChargingZone(
                        zone_code=zcode,
                        name=zname,
                        charging_type=ctype,
                        power_kw=pkw,
                        latitude=zlat,
                        longitude=zlon,
                        radius_m=rad,
                        route_code=rcode,
                    )
                )

        init_socs = {"MY-101": 82.0, "MY-102": 74.0, "MY-103": 61.0, "MY-104": 88.0, "MY-105": 69.0}
        for bcode, bus in buses_by_code.items():
            if not db.get(BusBatteryStatus, bus.id):
                pct = init_socs.get(bcode, 75.0)
                db.add(
                    BusBatteryStatus(
                        bus_id=bus.id,
                        bus_code=bcode,
                        battery_pct=pct,
                        capacity_kwh=220.0,
                        estimated_range_km=round((pct / 100.0) * (220.0 / 1.25), 1),
                        charging_state="DISCHARGING",
                    )
                )

        db.commit()
        print("Database seeded successfully with Mysuru pilot data.")
    finally:
        db.close()


if __name__ == "__main__":
    seed()
