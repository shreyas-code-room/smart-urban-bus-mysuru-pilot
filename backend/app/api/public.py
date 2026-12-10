"""Public read-only API endpoints for unauthenticated Smart Urban Bus visitors."""
from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.buses import list_buses
from app.api.routes import list_routes, list_stops
from app.api.subsystems import (
    get_control_centre_overview,
    list_adas_events,
    list_charging_sessions,
    list_charging_zones,
    list_ev_batteries,
    list_v2i_junctions,
    list_v2i_requests,
)
from app.api.traffic import list_traffic_events
from app.database.session import get_db
from app.models.domain import Bus, BusStop, EtaPrediction, Route

router = APIRouter(prefix="/api/public", tags=["Public Dashboard"])


@router.get("/overview")
def public_overview(db: Session = Depends(get_db)):
    """Public summary KPIs for the Mysuru Smart Urban Bus dashboard."""
    ov = get_control_centre_overview(db=db)
    return {
        "total_buses": ov["total_buses"],
        "active_buses": ov["active_buses"],
        "inactive_buses": max(0, ov["total_buses"] - ov["active_buses"]),
        "delayed_buses": ov["delayed_buses"],
        "stale_buses": ov["stale_buses"],
        "active_traffic_incidents": ov["active_traffic_incidents"],
        "active_adas_alerts": ov["active_adas_alerts"],
        "v2i_priority_requests": ov["v2i_priority_requests"],
        "v2i_approved": ov["v2i_approved"],
        "active_ev_sessions": ov["active_ev_sessions"],
        "avg_battery_pct": ov["avg_battery_pct"],
        "simulation": ov["simulation"],
    }


@router.get("/buses")
def public_buses(
    route_code: Optional[str] = Query(default=None, max_length=32),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
):
    rows = list_buses(route_code=route_code, search=None, status_filter=None, db=db)
    return rows[offset : offset + limit]


@router.get("/routes")
def public_routes(
    search: Optional[str] = Query(default=None, max_length=100),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
):
    rows = list_routes(search=search, db=db)
    return rows[offset : offset + limit]


@router.get("/stops")
def public_stops(
    search: Optional[str] = Query(default=None, max_length=100),
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
):
    rows = list_stops(search=search, db=db)
    return rows[offset : offset + limit]


@router.get("/traffic/events")
def public_traffic_events(
    active_only: bool = Query(default=True),
    limit: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
):
    return list_traffic_events(active_only=active_only, db=db)[:limit]


@router.get("/eta")
def public_eta(
    bus_code: Optional[str] = Query(default=None, max_length=32),
    limit: int = Query(default=30, ge=1, le=100),
    db: Session = Depends(get_db),
):
    """Latest upcoming stop ETA predictions across active demonstration buses."""
    stmt = (
        select(EtaPrediction, Bus, BusStop, Route)
        .join(Bus, EtaPrediction.bus_id == Bus.id)
        .join(BusStop, EtaPrediction.stop_id == BusStop.id)
        .outerjoin(Route, Bus.assigned_route_id == Route.id)
        .order_by(EtaPrediction.predicted_arrival.asc())
        .limit(limit)
    )
    if bus_code:
        stmt = stmt.where(Bus.bus_code == bus_code)
    rows = db.execute(stmt).all()
    return [
        {
            "bus_code": bus.bus_code,
            "bus_name": bus.display_name,
            "route_code": route.route_code if route else None,
            "stop_code": stop.stop_code,
            "stop_name": stop.stop_name,
            "predicted_arrival_at": pred.predicted_arrival.isoformat(),
            "eta_seconds": max(0, round((pred.predicted_arrival - pred.generated_at).total_seconds())),
            "delay_seconds": round(pred.delay_seconds),
            "updated_at": pred.generated_at.isoformat() if pred.generated_at else None,
            "source_type": "SIMULATED_ETA",
        }
        for pred, bus, stop, route in rows
    ]


@router.get("/ev/status")
def public_ev_status(db: Session = Depends(get_db)):
    return {
        "batteries": list_ev_batteries(db=db),
        "charging_zones": list_charging_zones(db=db),
        "recent_sessions": list_charging_sessions(db=db)[:20],
    }


@router.get("/v2i/junctions")
def public_v2i_junctions(db: Session = Depends(get_db)):
    return {
        "junctions": list_v2i_junctions(db=db),
        "recent_requests": list_v2i_requests(db=db)[:20],
    }


@router.get("/adas/events")
def public_adas_events(
    limit: int = Query(default=30, ge=1, le=100),
    db: Session = Depends(get_db),
):
    return list_adas_events(status_filter=None, limit=limit, db=db)
