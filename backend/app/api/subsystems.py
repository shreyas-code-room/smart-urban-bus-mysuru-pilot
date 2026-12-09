from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.api.buses import serialize_live_bus
from app.api.routes import get_stop_detail
from app.core.config import get_settings
from app.core.security import require_roles
from app.database.session import get_db
from app.models.domain import (
    Bus,
    BusAssignment,
    BusStop,
    GpsLocation,
    Notification,
    Route,
    TrafficEvent,
    User,
)
from app.models.subsystems import (
    AdasEvent,
    BusBatteryStatus,
    ChargingSession,
    ChargingZone,
    EnergyRecord,
    Junction,
    SimulationEvent,
    TrafficSignal,
    TransitImportJob,
    V2IEvent,
    V2IRequest,
)
from app.services.adas_simulation import ADAS_CATALOG, resolve_adas_event, trigger_adas_event
from app.services.ev_charging_simulation import ensure_battery_status, update_bus_energy_and_charging
from app.services.simulation_manager import sim_manager
from app.services.v2i_simulation import decide_v2i_request, request_and_evaluate_tsp

router = APIRouter(tags=["Smart Corridor Subsystems"])


# --- Request Schemas ---
class AdasScenarioIn(BaseModel):
    bus_code: str = "MY-101"
    event_type: str = "PEDESTRIAN_DETECTED"
    severity: Optional[str] = None
    message: Optional[str] = None


class V2IScenarioIn(BaseModel):
    bus_code: str = "MY-102"
    junction_code: Optional[str] = None
    decision: Optional[str] = None  # APPROVED | REJECTED | None(auto)


class V2IDecisionIn(BaseModel):
    decision: str = Field(pattern="^(APPROVED|REJECTED)$")


class EvScenarioIn(BaseModel):
    bus_code: str = "MY-103"
    zone_code: Optional[str] = None
    duration_seconds: float = Field(default=60.0, ge=5.0, le=1800.0)


class ChargingZoneCreateIn(BaseModel):
    zone_code: str
    name: str
    charging_type: str = "OPPORTUNITY_INDUCTIVE"
    power_kw: float = 150.0
    latitude: float = Field(ge=12.0, le=12.6)
    longitude: float = Field(ge=76.3, le=77.0)
    radius_m: float = 180.0
    route_code: Optional[str] = None


class ImportPayloadIn(BaseModel):
    source_type: str = "MANUAL_DEMO_DATA"
    verification_status: str = "UNVERIFIED_IMPORT"
    records: list[dict[str, Any]]


def _find_bus_by_id_or_code(db: Session, bus_id: str) -> Bus:
    bus = db.scalars(select(Bus).where(or_(Bus.id == bus_id, Bus.bus_code == bus_id))).first()
    if not bus:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Bus not found")
    return bus


# =====================================================================
# MODULE 1: Fleet & Telemetry Enhancements
# =====================================================================
@router.get("/api/fleet/summary")
def get_fleet_summary(db: Session = Depends(get_db)) -> dict[str, Any]:
    settings = get_settings()
    buses = db.scalars(select(Bus).order_by(Bus.bus_code)).all()
    live_list = [serialize_live_bus(db, b) for b in buses]
    batteries = {bat.bus_id: bat for bat in db.scalars(select(BusBatteryStatus)).all()}

    items = []
    for lb in live_list:
        bat = batteries.get(lb.bus_id)
        items.append(
            {
                **lb.model_dump(mode="json"),
                "battery_pct": bat.battery_pct if bat else 78.0,
                "estimated_range_km": bat.estimated_range_km if bat else 140.0,
                "charging_state": bat.charging_state if bat else "IDLE",
            }
        )

    return {
        "total_buses": len(live_list),
        "active_buses": sum(1 for b in live_list if b.operational_status == "ACTIVE" and not b.is_stale),
        "delayed_buses": sum(1 for b in live_list if b.delay_seconds >= settings.ETA_DELAY_THRESHOLD),
        "stale_buses": sum(1 for b in live_list if b.is_stale or b.operational_status == "STALE"),
        "avg_battery_pct": round(
            sum(i["battery_pct"] for i in items) / max(1, len(items)), 1
        ),
        "gps_interval_seconds": settings.GPS_UPDATE_INTERVAL,
        "stale_threshold_seconds": settings.GPS_STALE_THRESHOLD_SECONDS,
        "fleet": items,
    }


@router.get("/api/telemetry/recent")
def get_telemetry_recent(
    limit: int = Query(default=25, ge=1, le=50),
    db: Session = Depends(get_db),
) -> list[dict[str, Any]]:
    rows = db.scalars(select(GpsLocation).order_by(GpsLocation.received_at.desc()).limit(limit)).all()
    buses_by_id = {b.id: b.bus_code for b in db.scalars(select(Bus)).all()}
    routes_by_id = {r.id: r.route_code for r in db.scalars(select(Route)).all()}
    return [
        {
            "id": r.id,
            "timestamp": r.recorded_at,
            "bus_code": buses_by_id.get(r.bus_id, r.bus_id),
            "route_code": routes_by_id.get(r.route_id, "UNASSIGNED") if r.route_id else "UNASSIGNED",
            "latitude": r.latitude,
            "longitude": r.longitude,
            "speed_kmh": r.speed_kmh,
            "heading": r.heading,
            "source_type": r.source_type,
            "simulation_flag": r.simulation_flag,
            "processing_status": "PROCESSED",
        }
        for r in rows
    ]


@router.get("/api/telemetry/health")
def get_telemetry_health(db: Session = Depends(get_db)) -> dict[str, Any]:
    state = sim_manager.get_state()
    buses = db.scalars(select(Bus)).all()
    live = [serialize_live_bus(db, b) for b in buses]
    return {
        "simulation_status": state["status"],
        "gps_interval_seconds": state["gps_update_interval_seconds"],
        "stale_threshold_seconds": state["gps_stale_threshold_seconds"],
        "last_update_at": state["last_update_at"],
        "next_expected_update_at": state["next_expected_update_at"],
        "healthy_buses": sum(1 for b in live if not b.is_stale),
        "stale_buses": [b.bus_code for b in live if b.is_stale],
        "data_source_label": state["data_source_label"],
    }


@router.get("/api/buses/{bus_id}/operational-status")
def get_bus_operational_status(bus_id: str, db: Session = Depends(get_db)) -> dict[str, Any]:
    bus = _find_bus_by_id_or_code(db, bus_id)
    live = serialize_live_bus(db, bus)
    bat = ensure_battery_status(db, bus)
    active_adas = db.scalars(
        select(AdasEvent).where(AdasEvent.bus_id == bus.id, AdasEvent.status == "ACTIVE")
    ).all()
    return {
        "bus": live.model_dump(mode="json"),
        "battery": {
            "battery_pct": bat.battery_pct,
            "estimated_range_km": bat.estimated_range_km,
            "charging_state": bat.charging_state,
            "source_type": bat.source_type,
        },
        "active_adas_alerts": len(active_adas),
    }


# =====================================================================
# MODULE 2: ADAS Safety Simulation
# =====================================================================
@router.get("/api/adas/events")
def list_adas_events(
    status_filter: Optional[str] = Query(default=None, alias="status"),
    limit: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
) -> list[dict[str, Any]]:
    stmt = select(AdasEvent).order_by(AdasEvent.created_at.desc()).limit(limit)
    if status_filter:
        stmt = stmt.where(AdasEvent.status == status_filter.upper())
    rows = db.scalars(stmt).all()
    return [
        {
            "id": e.id,
            "bus_id": e.bus_id,
            "bus_code": e.bus_code,
            "event_type": e.event_type,
            "severity": e.severity,
            "warning_message": e.warning_message,
            "latitude": e.latitude,
            "longitude": e.longitude,
            "speed_kmh": e.speed_kmh,
            "status": e.status,
            "source_type": e.source_type,
            "simulation_flag": e.simulation_flag,
            "scenario_id": e.scenario_id,
            "created_at": e.created_at,
            "resolved_at": e.resolved_at,
        }
        for e in rows
    ]


@router.get("/api/adas/events/{event_id}")
def get_adas_event(event_id: str, db: Session = Depends(get_db)) -> dict[str, Any]:
    e = db.get(AdasEvent, event_id)
    if not e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="ADAS event not found")
    return {
        "id": e.id,
        "bus_code": e.bus_code,
        "event_type": e.event_type,
        "severity": e.severity,
        "warning_message": e.warning_message,
        "status": e.status,
        "source_type": e.source_type,
        "simulation_flag": e.simulation_flag,
        "created_at": e.created_at,
        "resolved_at": e.resolved_at,
    }


@router.get("/api/adas/status")
def get_adas_status(db: Session = Depends(get_db)) -> dict[str, Any]:
    active = db.scalar(select(func.count(AdasEvent.id)).where(AdasEvent.status == "ACTIVE")) or 0
    resolved = db.scalar(select(func.count(AdasEvent.id)).where(AdasEvent.status == "RESOLVED")) or 0
    return {
        "active_warnings": active,
        "resolved_warnings": resolved,
        "supported_features": list(ADAS_CATALOG.keys()),
        "source_type": "SIMULATED_ADAS",
        "simulation_flag": True,
        "disclaimer": "Simulated software-level ADAS events; no physical sensor hardware connected.",
    }


@router.post("/api/admin/adas/scenarios", status_code=status.HTTP_201_CREATED)
async def create_adas_scenario_event(
    payload: AdasScenarioIn,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("admin", "operator")),
) -> dict[str, Any]:
    bus = _find_bus_by_id_or_code(db, payload.bus_code)
    ev = await trigger_adas_event(
        db,
        bus=bus,
        event_type=payload.event_type,
        severity_override=payload.severity,
        message_override=payload.message,
        scenario_id="SCENARIO_6_ADAS_SAFETY",
    )
    return {
        "id": ev.id,
        "bus_code": ev.bus_code,
        "event_type": ev.event_type,
        "severity": ev.severity,
        "warning_message": ev.warning_message,
        "status": ev.status,
        "source_type": ev.source_type,
        "simulation_flag": ev.simulation_flag,
    }


@router.post("/api/admin/adas/events/{event_id}/resolve")
async def resolve_adas_endpoint(
    event_id: str,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("admin", "operator")),
) -> dict[str, Any]:
    ev = await resolve_adas_event(db, event_id)
    if not ev:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="ADAS event not found")
    return {"id": ev.id, "status": ev.status, "resolved_at": ev.resolved_at}


# =====================================================================
# MODULE 3: V2I Communication & Transit Signal Priority (TSP)
# =====================================================================
@router.get("/api/v2i/junctions")
def list_v2i_junctions(db: Session = Depends(get_db)) -> list[dict[str, Any]]:
    junctions = db.scalars(select(Junction).order_by(Junction.junction_code)).all()
    signals = {s.junction_id: s for s in db.scalars(select(TrafficSignal)).all()}
    return [
        {
            "id": j.id,
            "junction_code": j.junction_code,
            "name": j.name,
            "latitude": j.latitude,
            "longitude": j.longitude,
            "rsu_id": j.rsu_id,
            "route_codes": j.route_codes,
            "signal_phase": signals[j.id].current_phase if j.id in signals else "GREEN_MAIN",
            "priority_active": signals[j.id].priority_active if j.id in signals else False,
            "source_type": j.source_type,
            "simulation_flag": j.simulation_flag,
        }
        for j in junctions
    ]


@router.get("/api/v2i/junctions/{junction_id}")
def get_v2i_junction(junction_id: str, db: Session = Depends(get_db)) -> dict[str, Any]:
    j = db.scalars(
        select(Junction).where(or_(Junction.id == junction_id, Junction.junction_code == junction_id))
    ).first()
    if not j:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Junction not found")
    sig = db.scalars(select(TrafficSignal).where(TrafficSignal.junction_id == j.id)).first()
    return {
        "id": j.id,
        "junction_code": j.junction_code,
        "name": j.name,
        "rsu_id": j.rsu_id,
        "signal_phase": sig.current_phase if sig else "GREEN_MAIN",
        "priority_active": sig.priority_active if sig else False,
        "source_type": j.source_type,
        "simulation_flag": j.simulation_flag,
    }


@router.get("/api/v2i/requests")
def list_v2i_requests(db: Session = Depends(get_db)) -> list[dict[str, Any]]:
    reqs = db.scalars(select(V2IRequest).order_by(V2IRequest.requested_at.desc()).limit(50)).all()
    junctions = {j.id: j for j in db.scalars(select(Junction)).all()}
    return [
        {
            "id": r.id,
            "junction_id": r.junction_id,
            "junction_code": junctions[r.junction_id].junction_code if r.junction_id in junctions else None,
            "junction_name": junctions[r.junction_id].name if r.junction_id in junctions else None,
            "bus_code": r.bus_code,
            "route_code": r.route_code,
            "request_type": r.request_type,
            "status": r.status,
            "reason": r.reason,
            "eta_gain_seconds": r.eta_gain_seconds,
            "source_type": r.source_type,
            "simulation_flag": r.simulation_flag,
            "requested_at": r.requested_at,
            "decided_at": r.decided_at,
        }
        for r in reqs
    ]


@router.get("/api/v2i/events")
def list_v2i_events(db: Session = Depends(get_db)) -> list[dict[str, Any]]:
    evs = db.scalars(select(V2IEvent).order_by(V2IEvent.created_at.desc()).limit(50)).all()
    return [
        {
            "id": e.id,
            "junction_id": e.junction_id,
            "bus_code": e.bus_code,
            "event_type": e.event_type,
            "message": e.message,
            "signal_phase": e.signal_phase,
            "source_type": e.source_type,
            "simulation_flag": e.simulation_flag,
            "created_at": e.created_at,
        }
        for e in evs
    ]


@router.post("/api/admin/v2i/scenarios", status_code=status.HTTP_201_CREATED)
async def trigger_v2i_scenario(
    payload: V2IScenarioIn,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("admin", "operator")),
) -> dict[str, Any]:
    bus = _find_bus_by_id_or_code(db, payload.bus_code)
    j = None
    if payload.junction_code:
        j = db.scalars(select(Junction).where(Junction.junction_code == payload.junction_code)).first()
    if not j:
        j = db.scalars(select(Junction).order_by(Junction.junction_code)).first()
    if not j:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No junctions configured")

    res = await request_and_evaluate_tsp(
        db,
        bus=bus,
        junction=j,
        auto_decide=True,
        force_decision=payload.decision,
        scenario_id="SCENARIO_7_V2I_PRIORITY",
    )
    req = res["request"]
    sig = res["signal"]
    return {
        "request_id": req.id,
        "bus_code": req.bus_code,
        "junction_code": j.junction_code,
        "status": req.status,
        "signal_phase": sig.current_phase,
        "eta_gain_seconds": req.eta_gain_seconds,
        "reason": req.reason,
        "source_type": "SIMULATED_V2I",
        "simulation_flag": True,
    }


@router.post("/api/admin/v2i/requests/{request_id}/decision")
async def decide_v2i_endpoint(
    request_id: str,
    payload: V2IDecisionIn,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("admin", "operator")),
) -> dict[str, Any]:
    req = db.get(V2IRequest, request_id)
    if not req:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="V2I request not found")
    j = db.get(Junction, req.junction_id)
    sig = db.scalars(select(TrafficSignal).where(TrafficSignal.junction_id == req.junction_id)).first()
    if not j or not sig:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Junction signal not found")
    updated = await decide_v2i_request(db, req=req, junction=j, signal=sig, decision=payload.decision)
    return {"id": updated.id, "status": updated.status, "signal_phase": sig.current_phase}


# =====================================================================
# MODULE 4: Dynamic EV Charging Simulation
# =====================================================================
@router.get("/api/ev/battery")
def list_ev_batteries(db: Session = Depends(get_db)) -> list[dict[str, Any]]:
    buses = db.scalars(select(Bus).order_by(Bus.bus_code)).all()
    out = []
    for b in buses:
        bat = ensure_battery_status(db, b)
        out.append(
            {
                "bus_id": bat.bus_id,
                "bus_code": bat.bus_code,
                "battery_pct": bat.battery_pct,
                "capacity_kwh": bat.capacity_kwh,
                "estimated_range_km": bat.estimated_range_km,
                "charging_state": bat.charging_state,
                "active_zone_id": bat.active_zone_id,
                "last_updated_at": bat.last_updated_at,
                "source_type": bat.source_type,
                "simulation_flag": bat.simulation_flag,
            }
        )
    db.commit()
    return out


@router.get("/api/ev/buses/{bus_id}")
def get_ev_bus_status(bus_id: str, db: Session = Depends(get_db)) -> dict[str, Any]:
    bus = _find_bus_by_id_or_code(db, bus_id)
    bat = ensure_battery_status(db, bus)
    records = db.scalars(
        select(EnergyRecord).where(EnergyRecord.bus_id == bus.id).order_by(EnergyRecord.recorded_at.desc()).limit(20)
    ).all()
    db.commit()
    return {
        "bus_code": bat.bus_code,
        "battery_pct": bat.battery_pct,
        "capacity_kwh": bat.capacity_kwh,
        "estimated_range_km": bat.estimated_range_km,
        "charging_state": bat.charging_state,
        "source_type": bat.source_type,
        "simulation_flag": bat.simulation_flag,
        "recent_energy_records": [
            {
                "distance_m": r.distance_m,
                "energy_consumed_kwh": r.energy_consumed_kwh,
                "energy_charged_kwh": r.energy_charged_kwh,
                "battery_pct": r.battery_pct,
                "recorded_at": r.recorded_at,
            }
            for r in records
        ],
    }


@router.get("/api/ev/charging-zones")
def list_charging_zones(db: Session = Depends(get_db)) -> list[dict[str, Any]]:
    zones = db.scalars(select(ChargingZone).order_by(ChargingZone.zone_code)).all()
    return [
        {
            "id": z.id,
            "zone_code": z.zone_code,
            "name": z.name,
            "charging_type": z.charging_type,
            "power_kw": z.power_kw,
            "latitude": z.latitude,
            "longitude": z.longitude,
            "radius_m": z.radius_m,
            "route_code": z.route_code,
            "source_type": z.source_type,
            "simulation_flag": z.simulation_flag,
        }
        for z in zones
    ]


@router.get("/api/ev/sessions")
def list_charging_sessions(db: Session = Depends(get_db)) -> list[dict[str, Any]]:
    sessions = db.scalars(select(ChargingSession).order_by(ChargingSession.started_at.desc()).limit(40)).all()
    return [
        {
            "id": s.id,
            "bus_code": s.bus_code,
            "zone_code": s.zone_code,
            "charging_type": s.charging_type,
            "power_kw": s.power_kw,
            "start_battery_pct": s.start_battery_pct,
            "current_battery_pct": s.current_battery_pct,
            "energy_delivered_kwh": s.energy_delivered_kwh,
            "duration_seconds": s.duration_seconds,
            "status": s.status,
            "started_at": s.started_at,
            "ended_at": s.ended_at,
            "source_type": s.source_type,
            "simulation_flag": s.simulation_flag,
        }
        for s in sessions
    ]


@router.post("/api/admin/ev/charging-zones", status_code=status.HTTP_201_CREATED)
def create_charging_zone(
    payload: ChargingZoneCreateIn,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("admin", "operator")),
) -> dict[str, Any]:
    if db.scalars(select(ChargingZone).where(ChargingZone.zone_code == payload.zone_code)).first():
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Charging zone already exists")
    zone = ChargingZone(**payload.model_dump())
    db.add(zone)
    db.commit()
    db.refresh(zone)
    return {"id": zone.id, "zone_code": zone.zone_code, "name": zone.name}


@router.post("/api/admin/ev/scenarios", status_code=status.HTTP_201_CREATED)
async def trigger_ev_scenario(
    payload: EvScenarioIn,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("admin", "operator")),
) -> dict[str, Any]:
    bus = _find_bus_by_id_or_code(db, payload.bus_code)
    zone = None
    if payload.zone_code:
        zone = db.scalars(select(ChargingZone).where(ChargingZone.zone_code == payload.zone_code)).first()
    if not zone:
        zone = db.scalars(select(ChargingZone).order_by(ChargingZone.zone_code)).first()
    if not zone:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No charging zones configured")

    # Simulate bus entering the charging zone and charging for `duration_seconds`
    bat = await update_bus_energy_and_charging(
        db,
        bus=bus,
        lat=zone.latitude,
        lon=zone.longitude,
        distance_moved_m=0.0,
        dt_seconds=payload.duration_seconds,
        scenario_id="SCENARIO_8_EV_CHARGING",
    )
    return {
        "bus_code": bus.bus_code,
        "zone_code": zone.zone_code,
        "zone_name": zone.name,
        "battery_pct": bat.battery_pct,
        "estimated_range_km": bat.estimated_range_km,
        "charging_state": bat.charging_state,
        "source_type": "SIMULATED_EV",
        "simulation_flag": True,
    }


# =====================================================================
# MODULE 5 & 6: Passenger Arrivals & Traffic Summary
# =====================================================================
@router.get("/api/passenger/stops/{stop_id}/arrivals")
def passenger_stop_arrivals(stop_id: str, db: Session = Depends(get_db)) -> dict[str, Any]:
    return get_stop_detail(stop_id, db)


@router.get("/api/passenger/service-status")
def passenger_service_status(db: Session = Depends(get_db)) -> dict[str, Any]:
    active_incidents = db.scalar(select(func.count(TrafficEvent.id)).where(TrafficEvent.ended_at.is_(None))) or 0
    recent_alerts = db.scalars(select(Notification).order_by(Notification.sent_at.desc()).limit(5)).all()
    return {
        "corridor_status": "DISRUPTED" if active_incidents > 0 else "NORMAL",
        "active_incidents": active_incidents,
        "recent_announcements": [
            {"id": n.id, "title": n.title, "message": n.message, "is_simulation": n.is_simulation}
            for n in recent_alerts
        ],
    }


@router.get("/api/traffic/summary")
def get_traffic_summary(db: Session = Depends(get_db)) -> dict[str, Any]:
    active = db.scalars(select(TrafficEvent).where(TrafficEvent.ended_at.is_(None))).all()
    by_sev: dict[str, int] = {}
    for ev in active:
        by_sev[ev.severity] = by_sev.get(ev.severity, 0) + 1
    return {
        "active_incidents": len(active),
        "severity_breakdown": by_sev,
        "traffic_provider": get_settings().TRAFFIC_PROVIDER,
    }


# =====================================================================
# MODULE 7: Central Intelligent Transport Control Centre
# =====================================================================
@router.get("/api/control-centre/overview")
def get_control_centre_overview(db: Session = Depends(get_db)) -> dict[str, Any]:
    settings = get_settings()
    buses = db.scalars(select(Bus)).all()
    live = [serialize_live_bus(db, b) for b in buses]
    batteries = db.scalars(select(BusBatteryStatus)).all()

    return {
        "total_buses": len(live),
        "active_buses": sum(1 for b in live if b.operational_status == "ACTIVE" and not b.is_stale),
        "delayed_buses": sum(1 for b in live if b.delay_seconds >= settings.ETA_DELAY_THRESHOLD),
        "stale_buses": sum(1 for b in live if b.is_stale or b.operational_status == "STALE"),
        "active_traffic_incidents": db.scalar(select(func.count(TrafficEvent.id)).where(TrafficEvent.ended_at.is_(None))) or 0,
        "active_adas_alerts": db.scalar(select(func.count(AdasEvent.id)).where(AdasEvent.status == "ACTIVE")) or 0,
        "v2i_priority_requests": db.scalar(select(func.count(V2IRequest.id))) or 0,
        "v2i_approved": db.scalar(select(func.count(V2IRequest.id)).where(V2IRequest.status == "APPROVED")) or 0,
        "active_ev_sessions": db.scalar(select(func.count(ChargingSession.id)).where(ChargingSession.status == "ACTIVE")) or 0,
        "notifications_sent": db.scalar(select(func.count(Notification.id))) or 0,
        "avg_battery_pct": round(
            sum(bat.battery_pct for bat in batteries) / max(1, len(batteries)), 1
        )
        if batteries
        else 78.0,
        "simulation": sim_manager.get_state(),
    }


@router.get("/api/control-centre/events")
def get_control_centre_events(
    limit: int = Query(default=40, ge=1, le=100),
    db: Session = Depends(get_db),
) -> list[dict[str, Any]]:
    rows = db.scalars(select(SimulationEvent).order_by(SimulationEvent.timestamp.desc()).limit(limit)).all()
    return [
        {
            "event_id": r.event_id,
            "event_type": r.event_type,
            "entity_type": r.entity_type,
            "entity_id": r.entity_id,
            "severity": r.severity,
            "source_type": r.source_type,
            "simulation_flag": r.simulation_flag,
            "scenario_id": r.scenario_id,
            "processing_status": r.processing_status,
            "payload": r.payload,
            "timestamp": r.timestamp,
        }
        for r in rows
    ]


@router.get("/api/control-centre/health")
def get_control_centre_health(db: Session = Depends(get_db)) -> dict[str, Any]:
    return {
        "backend": "HEALTHY",
        "gps_simulator": sim_manager.status,
        "adas_module": "SIMULATED_READY",
        "v2i_module": "SIMULATED_READY",
        "ev_charging_module": "SIMULATED_READY",
        "traffic_provider": get_settings().TRAFFIC_PROVIDER,
        "routes_configured": db.scalar(select(func.count(Route.id))) or 0,
    }


# =====================================================================
# MODULE 8: Structured Transit Data Import APIs
# =====================================================================
@router.post("/api/admin/data-import/validate")
def validate_transit_import(
    payload: ImportPayloadIn,
    _: User = Depends(require_roles("admin", "operator")),
) -> dict[str, Any]:
    errors: list[str] = []
    for idx, rec in enumerate(payload.records):
        if "latitude" in rec and not (11.5 <= float(rec["latitude"]) <= 13.5):
            errors.append(f"Row {idx}: latitude out of Mysuru region bounds")
        if "longitude" in rec and not (75.5 <= float(rec["longitude"]) <= 77.8):
            errors.append(f"Row {idx}: longitude out of Mysuru region bounds")
    return {
        "valid": len(errors) == 0,
        "total_records": len(payload.records),
        "error_count": len(errors),
        "errors": errors,
        "source_type": payload.source_type,
        "verification_status": payload.verification_status,
    }


@router.post("/api/admin/data-import/stops", status_code=status.HTTP_201_CREATED)
def import_stops_api(
    payload: ImportPayloadIn,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles("admin", "operator")),
) -> dict[str, Any]:
    processed = 0
    rejected = 0
    errors: list[str] = []
    for idx, rec in enumerate(payload.records):
        try:
            lat = float(rec["latitude"])
            lon = float(rec["longitude"])
            if not (11.5 <= lat <= 13.5 and 75.5 <= lon <= 77.8):
                raise ValueError("Coordinates out of Mysuru region bounds")
            existing = db.scalars(select(BusStop).where(BusStop.stop_code == rec["stop_code"])).first()
            if existing:
                existing.stop_name = rec["stop_name"]
                existing.latitude = lat
                existing.longitude = lon
                existing.source_type = rec.get("source_type", payload.source_type)
                existing.verification_status = rec.get("verification_status", payload.verification_status)
            else:
                db.add(
                    BusStop(
                        stop_code=rec["stop_code"],
                        stop_name=rec["stop_name"],
                        latitude=lat,
                        longitude=lon,
                        landmark=rec.get("landmark"),
                        source_type=rec.get("source_type", payload.source_type),
                        verification_status=rec.get("verification_status", payload.verification_status),
                    )
                )
            processed += 1
        except Exception as exc:
            rejected += 1
            errors.append(f"Row {idx}: {exc}")

    job = TransitImportJob(
        dataset_type="stops",
        source_type=payload.source_type,
        verification_status=payload.verification_status,
        records_processed=processed,
        records_rejected=rejected,
        status="COMPLETED" if rejected == 0 else "COMPLETED_WITH_ERRORS",
        errors=errors,
        created_by=user.id,
    )
    db.add(job)
    db.commit()
    return {"job_id": job.id, "processed": processed, "rejected": rejected, "errors": errors}


@router.post("/api/admin/data-import/buses", status_code=status.HTTP_201_CREATED)
def import_buses_api(
    payload: ImportPayloadIn,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles("admin", "operator")),
) -> dict[str, Any]:
    processed = 0
    rejected = 0
    errors: list[str] = []
    for idx, rec in enumerate(payload.records):
        try:
            route = None
            if rec.get("route_code"):
                route = db.scalars(select(Route).where(Route.route_code == rec["route_code"])).first()
            existing = db.scalars(select(Bus).where(Bus.bus_code == rec["bus_code"])).first()
            if not existing:
                b = Bus(
                    bus_code=rec["bus_code"],
                    display_name=rec.get("display_name", rec["bus_code"]),
                    vehicle_type=rec.get("vehicle_type", "Electric Urban Bus"),
                    assigned_route_id=route.id if route else None,
                    operational_status=rec.get("operational_status", "IDLE"),
                    data_mode=rec.get("source_type", payload.source_type),
                )
                db.add(b)
                db.flush()
                if route:
                    db.add(BusAssignment(bus_id=b.id, route_id=route.id))
            processed += 1
        except Exception as exc:
            rejected += 1
            errors.append(f"Row {idx}: {exc}")

    job = TransitImportJob(
        dataset_type="buses",
        source_type=payload.source_type,
        verification_status=payload.verification_status,
        records_processed=processed,
        records_rejected=rejected,
        status="COMPLETED" if rejected == 0 else "COMPLETED_WITH_ERRORS",
        errors=errors,
        created_by=user.id,
    )
    db.add(job)
    db.commit()
    return {"job_id": job.id, "processed": processed, "rejected": rejected, "errors": errors}


@router.get("/api/admin/data-import/jobs")
def list_import_jobs(
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("admin", "operator")),
) -> list[dict[str, Any]]:
    jobs = db.scalars(select(TransitImportJob).order_by(TransitImportJob.created_at.desc()).limit(30)).all()
    return [
        {
            "id": j.id,
            "dataset_type": j.dataset_type,
            "source_type": j.source_type,
            "verification_status": j.verification_status,
            "records_processed": j.records_processed,
            "records_rejected": j.records_rejected,
            "status": j.status,
            "errors": j.errors,
            "created_at": j.created_at,
        }
        for j in jobs
    ]
