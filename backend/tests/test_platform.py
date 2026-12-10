import os
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

os.environ["DISABLE_BG_SIMULATOR"] = "1"
os.environ["APP_ENV"] = "test"

ROOT_DIR = Path(__file__).resolve().parents[2]
BACKEND_DIR = ROOT_DIR / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.core.security import hash_password
from app.database.session import Base, get_db
from app.main import app
from app.models.domain import (
    Bus,
    BusAssignment,
    BusStop,
    LiveBusStatus,
    Notification,
    RoadSegment,
    Route,
    RouteStop,
    User,
)

TEST_DB_PATH = ROOT_DIR / "data" / "pytest_smart_urban_bus.db"
TEST_ENGINE = create_engine(
    f"sqlite:///{TEST_DB_PATH.as_posix()}",
    connect_args={"check_same_thread": False},
)
TestSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=TEST_ENGINE)


@pytest.fixture(scope="module", autouse=True)
def setup_test_db():
    if TEST_DB_PATH.exists():
        TEST_DB_PATH.unlink()
    Base.metadata.create_all(bind=TEST_ENGINE)

    db = TestSessionLocal()
    try:
        admin = User(
            name="Admin",
            email="admin@test.in",
            password_hash=hash_password("Admin@123"),
            role="admin",
        )
        passenger = User(
            name="Passenger",
            email="passenger@test.in",
            password_hash=hash_password("Pass@123"),
            role="passenger",
        )
        db.add_all([admin, passenger])
        db.flush()

        s1 = BusStop(
            stop_code="MYS-CBS",
            stop_name="Mysuru City Bus Stand",
            latitude=12.30799,
            longitude=76.65363,
            source_type="OSM",
            verification_status="VERIFIED_OSM",
        )
        s2 = BusStop(
            stop_code="MYS-VJY",
            stop_name="Vijayanagar Water Tank",
            latitude=12.32923,
            longitude=76.61354,
            source_type="OSM",
            verification_status="VERIFIED_OSM",
        )
        s3 = BusStop(
            stop_code="MYS-HBL",
            stop_name="Hebbal Circle",
            latitude=12.34997,
            longitude=76.62500,
            source_type="OSM",
            verification_status="VERIFIED_OSM",
        )
        db.add_all([s1, s2, s3])
        db.flush()

        r_vjy = Route(
            route_code="MY-R02",
            route_name="City Bus Stand -> Vijayanagar",
            direction="OUTBOUND",
            route_geojson={
                "type": "LineString",
                "coordinates": [[76.65363, 12.30799], [76.6350, 12.3180], [76.61354, 12.32923]],
            },
            total_distance=5100.0,
            estimated_duration=800,
            source_type="OSM",
            verification_status="CURATED_DEMO_OSRM_VERIFIED",
        )
        r_hbl = Route(
            route_code="MY-R01",
            route_name="City Bus Stand -> Hebbal",
            direction="OUTBOUND",
            route_geojson={
                "type": "LineString",
                "coordinates": [[76.65363, 12.30799], [76.6545, 12.3267], [76.62500, 12.34997]],
            },
            total_distance=6200.0,
            estimated_duration=950,
            source_type="OSM",
            verification_status="CURATED_DEMO_OSRM_VERIFIED",
        )
        db.add_all([r_vjy, r_hbl])
        db.flush()

        db.add_all(
            [
                RouteStop(route_id=r_vjy.id, stop_id=s1.id, stop_sequence=1, dwell_time_seconds=20, distance_from_start_m=0.0),
                RouteStop(route_id=r_vjy.id, stop_id=s2.id, stop_sequence=2, dwell_time_seconds=20, distance_from_start_m=5100.0),
                RouteStop(route_id=r_hbl.id, stop_id=s1.id, stop_sequence=1, dwell_time_seconds=20, distance_from_start_m=0.0),
                RouteStop(route_id=r_hbl.id, stop_id=s3.id, stop_sequence=2, dwell_time_seconds=20, distance_from_start_m=6200.0),
            ]
        )

        seg_vjy = RoadSegment(
            id="MY-R02-SEG-1",
            road_name="Hunsur Road Corridor",
            road_type="primary",
            baseline_speed_kmh=26.0,
            source_type="OSM",
            geometry_geojson={
                "type": "LineString",
                "coordinates": [[76.6350, 12.3180], [76.61354, 12.32923]],
            },
        )
        db.add(seg_vjy)

        b1 = Bus(
            bus_code="MY-102",
            display_name="Demo Bus 102",
            assigned_route_id=r_vjy.id,
            operational_status="ACTIVE",
            data_mode="SIMULATED_GPS",
        )
        b2 = Bus(
            bus_code="MY-101",
            display_name="Demo Bus 101",
            assigned_route_id=r_hbl.id,
            operational_status="ACTIVE",
            data_mode="SIMULATED_GPS",
        )
        db.add_all([b1, b2])
        db.flush()

        now = datetime.now(timezone.utc)
        db.add_all(
            [
                BusAssignment(bus_id=b1.id, route_id=r_vjy.id),
                BusAssignment(bus_id=b2.id, route_id=r_hbl.id),
                LiveBusStatus(
                    bus_id=b1.id,
                    latitude=12.3095,
                    longitude=76.6500,
                    current_speed=25.0,
                    heading=295.0,
                    next_stop_id=s2.id,
                    last_updated_at=now,
                    operational_status="ACTIVE",
                    data_source="SIMULATED_GPS",
                    simulation_flag=True,
                ),
                LiveBusStatus(
                    bus_id=b2.id,
                    latitude=12.3267,
                    longitude=76.6545,
                    current_speed=25.0,
                    heading=350.0,
                    next_stop_id=s3.id,
                    last_updated_at=now,
                    operational_status="ACTIVE",
                    data_source="SIMULATED_GPS",
                    simulation_flag=True,
                ),
            ]
        )
        db.commit()
    finally:
        db.close()

    def override_get_db():
        s = TestSessionLocal()
        try:
            yield s
        finally:
            s.close()

    app.dependency_overrides[get_db] = override_get_db
    yield
    app.dependency_overrides.clear()
    TEST_ENGINE.dispose()
    if TEST_DB_PATH.exists():
        TEST_DB_PATH.unlink()


client = TestClient(app)


def _login(email: str, password: str) -> str:
    resp = client.post("/api/auth/login", json={"email": email, "password": password})
    assert resp.status_code == 200
    return resp.json()["access_token"]


def test_auth_and_rbac():
    # Register new passenger
    reg = client.post(
        "/api/auth/register",
        json={"name": "Rohan", "email": "rohan@test.in", "password": "Password123"},
    )
    assert reg.status_code == 201
    passenger_token = reg.json()["access_token"]

    # Passenger cannot access admin route creation
    forbidden = client.post(
        "/api/admin/buses",
        headers={"Authorization": f"Bearer {passenger_token}"},
        json={"bus_code": "MY-999", "display_name": "Unauthorized Bus"},
    )
    assert forbidden.status_code == 403

    admin_token = _login("admin@test.in", "Admin@123")
    me = client.get("/api/auth/me", headers={"Authorization": f"Bearer {admin_token}"})
    assert me.status_code == 200
    assert me.json()["role"] == "admin"


def test_routes_stops_and_nearby():
    routes = client.get("/api/routes")
    assert routes.status_code == 200
    assert len(routes.json()) == 2

    nearby = client.get("/api/stops/nearby", params={"lat": 12.308, "lon": 76.653, "radius_m": 1000})
    assert nearby.status_code == 200
    assert nearby.json()[0]["stop_code"] == "MYS-CBS"


def test_gps_validation_and_ingestion():
    # Out-of-bounds Mysuru latitude rejected
    bad = client.post(
        "/api/telemetry/gps",
        json={
            "bus_id": "MY-102",
            "latitude": 28.6139,
            "longitude": 77.2090,
            "speed_kmh": 20.0,
            "heading": 90.0,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        },
    )
    assert bad.status_code == 422

    ts = datetime.now(timezone.utc).isoformat()
    ok = client.post(
        "/api/telemetry/gps",
        json={
            "bus_id": "MY-102",
            "route_id": "MY-R02",
            "latitude": 12.3120,
            "longitude": 76.6450,
            "speed_kmh": 24.0,
            "heading": 295.0,
            "timestamp": ts,
            "source_type": "SIMULATED_GPS",
            "simulation_flag": True,
        },
    )
    assert ok.status_code == 200
    assert ok.json()["status"] == "accepted"

    # Duplicate timestamp ignored cleanly
    dup = client.post(
        "/api/telemetry/gps",
        json={
            "bus_id": "MY-102",
            "route_id": "MY-R02",
            "latitude": 12.3120,
            "longitude": 76.6450,
            "speed_kmh": 24.0,
            "heading": 295.0,
            "timestamp": ts,
        },
    )
    assert dup.status_code == 200
    assert dup.json()["status"] == "duplicate_ignored"


def test_end_to_end_traffic_delay_notification_dedup_and_recovery():
    admin_token = _login("admin@test.in", "Admin@123")
    passenger_token = _login("passenger@test.in", "Pass@123")

    # Passenger subscribes to route MY-R02
    r02 = client.get("/api/routes/MY-R02").json()
    sub = client.post(
        "/api/notifications/subscriptions",
        headers={"Authorization": f"Bearer {passenger_token}"},
        json={"route_id": r02["id"]},
    )
    assert sub.status_code == 201

    # Register device token
    tok = client.post(
        "/api/notifications/device-token",
        headers={"Authorization": f"Bearer {passenger_token}"},
        json={"device_token": "fcm-demo-token-android-001", "platform": "android"},
    )
    assert tok.status_code == 201

    # Trigger HEAVY congestion on MY-R02-SEG-1
    ev_resp = client.post(
        "/api/admin/traffic-events",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={
            "event_type": "HEAVY_CONGESTION",
            "severity": "HEAVY",
            "affected_segment_id": "MY-R02-SEG-1",
            "source_type": "SIMULATED_TRAFFIC",
            "simulation_flag": True,
            "notes": "E2E test congestion",
        },
    )
    assert ev_resp.status_code == 201
    ev_data = ev_resp.json()
    assert "MY-102" in ev_data["affected_buses"]
    # MY-101 on MY-R01 does not traverse Hunsur Rd segment
    assert "MY-101" not in ev_data["affected_buses"]

    # Check ETA reflects delay > 300s and notification was created
    eta_102 = client.get("/api/buses/MY-102/eta").json()
    assert eta_102["traffic_status"] == "HEAVY"
    assert eta_102["stops"][0]["delay_seconds"] >= 300

    notifs_before = client.get(
        "/api/notifications", headers={"Authorization": f"Bearer {passenger_token}"}
    ).json()
    delay_notifs = [n for n in notifs_before if n["notification_type"] == "TRAFFIC_DELAY"]
    assert len(delay_notifs) == 1

    # Send another GPS tick while congested -> deduplication/cooldown prevents duplicate alert
    client.post(
        "/api/telemetry/gps",
        json={
            "bus_id": "MY-102",
            "route_id": "MY-R02",
            "latitude": 12.3135,
            "longitude": 76.6425,
            "speed_kmh": 8.0,
            "heading": 295.0,
            "timestamp": (datetime.now(timezone.utc) + timedelta(seconds=5)).isoformat(),
        },
    )
    notifs_after = client.get(
        "/api/notifications", headers={"Authorization": f"Bearer {passenger_token}"}
    ).json()
    delay_notifs_after = [n for n in notifs_after if n["notification_type"] == "TRAFFIC_DELAY"]
    assert len(delay_notifs_after) == 1

    # Resolve traffic event -> recovery notification sent and ETA returns to NORMAL
    res_resp = client.post(
        f"/api/admin/traffic-events/{ev_data['id']}/resolve",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert res_resp.status_code == 200
    assert res_resp.json()["severity"] == "RECOVERY"

    eta_recovered = client.get("/api/buses/MY-102/eta").json()
    assert eta_recovered["traffic_status"] == "NORMAL"

    notifs_recovered = client.get(
        "/api/notifications", headers={"Authorization": f"Bearer {passenger_token}"}
    ).json()
    assert any(n["notification_type"] == "TRAFFIC_RECOVERY" for n in notifs_recovered)


def test_websocket_live_and_stale_scenario():
    admin_token = _login("admin@test.in", "Admin@123")
    with client.websocket_connect("/ws/live") as ws:
        # Trigger GPS update and verify WebSocket broadcast arrives
        client.post(
            "/api/telemetry/gps",
            json={
                "bus_id": "MY-101",
                "route_id": "MY-R01",
                "latitude": 12.3300,
                "longitude": 76.6520,
                "speed_kmh": 26.0,
                "heading": 340.0,
                "timestamp": (datetime.now(timezone.utc) + timedelta(seconds=10)).isoformat(),
            },
        )
        msg = ws.receive_json()
        assert msg["event_type"] == "bus.location.updated"
        assert msg["entity"]["id"] == "MY-101"

    # Trigger Scenario 5: GPS disconnection -> MY-102 marked STALE
    sc5 = client.post(
        "/api/admin/simulations/scenario",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={"scenario_id": "SCENARIO_5_GPS_STALE", "bus_code": "MY-102"},
    )
    assert sc5.status_code == 200
    bus_102 = client.get("/api/buses/MY-102").json()
    assert bus_102["is_stale"] is True
    assert bus_102["operational_status"] == "STALE"


def test_external_traffic_sync_fallback_and_tomtom_classification(monkeypatch):
    from app.core.config import get_settings

    settings = get_settings()
    monkeypatch.setattr(settings, "TOMTOM_API_KEY", "")
    monkeypatch.setattr(settings, "HERE_API_KEY", "")

    # Without API keys configured, returns transparent simulation fallback
    fallback = client.post("/api/traffic/sync-external")
    assert fallback.status_code == 200
    assert fallback.json()["synced"] is False
    assert fallback.json()["provider"] == "simulation_fallback"

    from app.services.external_traffic import _classify_tomtom_speed, _classify_here_jam

    assert _classify_tomtom_speed(10.0, 30.0, False) == "HEAVY"
    assert _classify_tomtom_speed(18.0, 30.0, False) == "MODERATE"
    assert _classify_tomtom_speed(28.0, 30.0, False) == "NORMAL"
    assert _classify_tomtom_speed(0.0, 30.0, True) == "BLOCKED"
    assert _classify_here_jam(7.5) == "HEAVY"
    assert _classify_here_jam(4.5) == "MODERATE"
    assert _classify_here_jam(1.0) == "NORMAL"


def test_15s_simulation_monitor_and_recent_telemetry():
    from app.core.config import get_settings

    settings = get_settings()
    assert settings.GPS_UPDATE_INTERVAL == 15.0
    assert settings.GPS_STALE_THRESHOLD_SECONDS == 45

    sim_status = client.get("/api/simulations/status")
    assert sim_status.status_code == 200
    s_data = sim_status.json()
    assert s_data["gps_update_interval_seconds"] == 15.0
    assert s_data["gps_stale_threshold_seconds"] == 45
    assert s_data["data_source_label"] == "SIMULATED_GPS (Demo Only)"

    recent = client.get("/api/simulations/telemetry/recent", params={"limit": 25})
    assert recent.status_code == 200
    rows = recent.json()
    assert len(rows) >= 1
    assert rows[0]["source_type"] == "SIMULATED_GPS"
    assert rows[0]["simulation_flag"] is True
    assert rows[0]["processing_status"] == "PROCESSED"


def test_structured_import_preserves_provenance():
    sys.path.insert(0, str(ROOT_DIR / "scripts"))
    from import_routes import import_transit_data

    counts = import_transit_data(
        stops_path=ROOT_DIR / "data" / "stops" / "mysuru_stops.json",
        routes_path=ROOT_DIR / "data" / "routes" / "mysuru_routes.json",
        default_source="OSM",
        default_verification="CURATED_DEMO_OSRM_VERIFIED",
    )
    assert counts["routes_upserted"] == 3
    assert counts["stops_upserted"] >= 15


def test_adas_v2i_ev_control_centre_and_integrated_scenario():
    from app.models.subsystems import ChargingZone, Junction, TrafficSignal

    # Seed junction and charging zone in test DB
    db = TestSessionLocal()
    try:
        j = Junction(
            junction_code="JNC-TEST-01",
            name="Test K.R. Circle RSU",
            latitude=12.30820,
            longitude=76.65180,
            rsu_id="RSU-TEST-01",
            route_codes=["MY-R02"],
        )
        db.add(j)
        db.flush()
        db.add(TrafficSignal(junction_id=j.id, current_phase="GREEN_MAIN"))
        db.add(
            ChargingZone(
                zone_code="CZ-TEST-01",
                name="Test CBS Opportunity Charger",
                charging_type="OPPORTUNITY_INDUCTIVE",
                power_kw=150.0,
                latitude=12.30799,
                longitude=76.65363,
                radius_m=180.0,
                route_code="MY-R02",
            )
        )
        db.commit()
    finally:
        db.close()

    admin_token = _login("admin@test.in", "Admin@123")
    headers = {"Authorization": f"Bearer {admin_token}"}

    # Fleet summary & telemetry health
    fleet = client.get("/api/fleet/summary")
    assert fleet.status_code == 200
    assert fleet.json()["total_buses"] == 2
    assert client.get("/api/telemetry/health").status_code == 200

    # Module 2: ADAS create & resolve
    adas = client.post(
        "/api/admin/adas/scenarios",
        headers=headers,
        json={"bus_code": "MY-101", "event_type": "PEDESTRIAN_DETECTED"},
    )
    assert adas.status_code == 201
    adas_id = adas.json()["id"]
    assert adas.json()["source_type"] == "SIMULATED_ADAS"
    res_adas = client.post(f"/api/admin/adas/events/{adas_id}/resolve", headers=headers)
    assert res_adas.status_code == 200
    assert res_adas.json()["status"] == "RESOLVED"

    # Module 3: V2I & TSP
    v2i = client.post(
        "/api/admin/v2i/scenarios",
        headers=headers,
        json={"bus_code": "MY-102", "junction_code": "JNC-TEST-01"},
    )
    assert v2i.status_code == 201
    assert v2i.json()["status"] == "APPROVED"
    assert v2i.json()["signal_phase"] == "PRIORITY_TRANSIT"

    # Module 4: EV Charging
    ev = client.post(
        "/api/admin/ev/scenarios",
        headers=headers,
        json={"bus_code": "MY-102", "zone_code": "CZ-TEST-01", "duration_seconds": 120},
    )
    assert ev.status_code == 201
    assert ev.json()["charging_state"] == "CHARGING"
    assert len(client.get("/api/ev/sessions").json()) >= 1

    # Module 8: Data Import validation & stop import
    val = client.post(
        "/api/admin/data-import/validate",
        headers=headers,
        json={
            "source_type": "MANUAL_DEMO_DATA",
            "verification_status": "CURATED_DEMO",
            "records": [{"stop_code": "MYS-BAD", "stop_name": "Bad", "latitude": 28.0, "longitude": 77.0}],
        },
    )
    assert val.status_code == 200
    assert val.json()["valid"] is False

    # Scenario 9: Integrated Smart Corridor
    sc9 = client.post(
        "/api/admin/simulations/scenario",
        headers=headers,
        json={"scenario_id": "SCENARIO_9_INTEGRATED_SMART_CORRIDOR"},
    )
    assert sc9.status_code == 200
    assert sc9.json()["v2i_status"] == "APPROVED"

    # Module 7: Control Centre Overview & Events
    cc = client.get("/api/control-centre/overview")
    assert cc.status_code == 200
    assert cc.json()["active_adas_alerts"] >= 1
    assert len(client.get("/api/control-centre/events").json()) >= 1


def test_public_dashboard_endpoints_and_admin_protection():
    # All /api/public/* GET endpoints must work without Authorization headers
    for ep in [
        "/api/public/overview",
        "/api/public/buses",
        "/api/public/routes",
        "/api/public/stops",
        "/api/public/traffic/events",
        "/api/public/eta",
        "/api/public/ev/status",
        "/api/public/v2i/junctions",
        "/api/public/adas/events",
    ]:
        r = client.get(ep)
        assert r.status_code == 200, f"{ep} returned {r.status_code}"

    # Admin write operations remain protected
    assert client.post("/api/admin/buses", json={}).status_code == 401
    assert client.post("/api/admin/traffic-events", json={}).status_code == 401
