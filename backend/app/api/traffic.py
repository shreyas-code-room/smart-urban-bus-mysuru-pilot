from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import require_roles
from app.database.session import get_db
from app.models.domain import (
    AuditLog,
    Bus,
    RoadSegment,
    Route,
    TrafficEvent,
    User,
)
from app.schemas.domain import (
    RoadSegmentOut,
    TrafficEventCreate,
    TrafficEventOut,
    TrafficEventUpdate,
)
from app.services.eta_service import compute_bus_etas
from app.services.external_traffic import sync_external_traffic
from app.services.geo import geometries_intersect_or_near
from app.services.notification_service import dispatch_targeted_notifications, evaluate_delay_and_notify
from app.websocket.manager import ws_manager

router = APIRouter(tags=["Traffic Monitoring"])


def _affected_buses_for_event(db: Session, ev: TrafficEvent) -> list[str]:
    seg_geojson = ev.affected_geojson
    if not seg_geojson and ev.affected_segment_id:
        seg = db.get(RoadSegment, ev.affected_segment_id)
        if seg:
            seg_geojson = seg.geometry_geojson
    if not seg_geojson:
        return []

    affected: list[str] = []
    routes = db.scalars(select(Route).where(Route.is_active.is_(True))).all()
    for r in routes:
        if geometries_intersect_or_near(r.route_geojson, seg_geojson, threshold_m=150.0):
            for b in r.buses:
                affected.append(b.bus_code)
    return sorted(set(affected))


def _serialize_event(db: Session, ev: TrafficEvent) -> TrafficEventOut:
    seg = db.get(RoadSegment, ev.affected_segment_id) if ev.affected_segment_id else None
    return TrafficEventOut(
        id=ev.id,
        event_type=ev.event_type,
        severity=ev.severity,
        affected_segment_id=ev.affected_segment_id,
        road_name=seg.road_name if seg else None,
        affected_geojson=ev.affected_geojson or (seg.geometry_geojson if seg else None),
        started_at=ev.started_at,
        expected_end_at=ev.expected_end_at,
        ended_at=ev.ended_at,
        source_type=ev.source_type,
        simulation_flag=ev.simulation_flag,
        notes=ev.notes,
        affected_buses=_affected_buses_for_event(db, ev),
    )


def _recompute_impacted_buses(db: Session, ev: TrafficEvent, is_recovery: bool = False) -> list[dict[str, Any]]:
    affected_codes = _affected_buses_for_event(db, ev)
    notifs_out: list[dict[str, Any]] = []
    if not affected_codes:
        return notifs_out
    buses = db.scalars(select(Bus).where(Bus.bus_code.in_(affected_codes))).all()
    for bus in buses:
        eta_summary = compute_bus_etas(db, bus, bus.live_status, persist=True)
        if is_recovery:
            pred_min = max(1, round((eta_summary.get("next_eta_seconds") or 360) / 60))
            sim_prefix = "[DEMO SIMULATION] " if ev.simulation_flag else ""
            created = dispatch_targeted_notifications(
                db,
                bus=bus,
                route=bus.assigned_route,
                stop_id=eta_summary.get("next_stop_id"),
                event_id=f"recovery:{ev.id}:{bus.bus_code}",
                notification_type="TRAFFIC_RECOVERY",
                title=f"{sim_prefix}Traffic Cleared – {bus.bus_code}",
                message=(
                    f"{sim_prefix}Traffic has cleared along your bus route ({bus.bus_code}). "
                    f"Your updated arrival time is {pred_min} minutes."
                ),
                is_simulation=ev.simulation_flag,
            )
        else:
            created = evaluate_delay_and_notify(
                db,
                bus=bus,
                route=bus.assigned_route,
                eta_summary=eta_summary,
                is_simulation=ev.simulation_flag,
            )
        for n in created:
            notifs_out.append(
                {
                    "id": n.id,
                    "title": n.title,
                    "message": n.message,
                    "notification_type": n.notification_type,
                    "bus_code": bus.bus_code,
                    "is_simulation": n.is_simulation,
                }
            )
    return notifs_out


@router.get("/api/traffic/segments", response_model=list[RoadSegmentOut])
def list_segments(db: Session = Depends(get_db)):
    segs = db.scalars(select(RoadSegment).order_by(RoadSegment.id)).all()
    return [RoadSegmentOut.model_validate(s) for s in segs]


@router.get("/api/traffic/provider-status")
def get_provider_status():
    settings = get_settings()
    has_tomtom = bool(settings.TOMTOM_API_KEY.strip())
    has_here = bool(settings.HERE_API_KEY.strip())
    active = "simulation_fallback"
    if settings.TRAFFIC_PROVIDER == "tomtom" and has_tomtom:
        active = "tomtom"
    elif settings.TRAFFIC_PROVIDER == "here" and has_here:
        active = "here"
    elif has_tomtom:
        active = "tomtom"
    elif has_here:
        active = "here"
    return {
        "configured_provider": settings.TRAFFIC_PROVIDER,
        "active_provider": active,
        "tomtom_configured": has_tomtom,
        "here_configured": has_here,
        "fallback_mode": active == "simulation_fallback",
    }


@router.post("/api/traffic/sync-external")
async def trigger_external_traffic_sync(db: Session = Depends(get_db)):
    try:
        result = sync_external_traffic(db)
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"External traffic API error: {exc}",
        ) from exc

    if result.get("synced"):
        # Recompute ETAs for all active buses and broadcast update
        buses = db.scalars(select(Bus)).all()
        for bus in buses:
            compute_bus_etas(db, bus, bus.live_status, persist=True)
        db.commit()
        await ws_manager.broadcast_event(
            event_type="traffic.event.updated",
            entity_type="traffic_provider",
            entity_id=result["provider"],
            payload=result,
            source_type="EXTERNAL_TRAFFIC_API",
            simulation_flag=False,
        )
    return result


@router.get("/api/traffic/events", response_model=list[TrafficEventOut])
def list_traffic_events(
    active_only: bool = Query(default=False),
    db: Session = Depends(get_db),
):
    stmt = select(TrafficEvent)
    if active_only:
        stmt = stmt.where(TrafficEvent.ended_at.is_(None))
    events = db.scalars(stmt.order_by(TrafficEvent.started_at.desc())).all()
    return [_serialize_event(db, ev) for ev in events]


@router.post("/api/admin/traffic-events", response_model=TrafficEventOut, status_code=status.HTTP_201_CREATED)
async def create_traffic_event(
    payload: TrafficEventCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "operator")),
):
    affected_geojson = payload.affected_geojson
    if payload.affected_segment_id:
        seg = db.get(RoadSegment, payload.affected_segment_id)
        if not seg:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Road segment not found")
        affected_geojson = affected_geojson or seg.geometry_geojson

    ev = TrafficEvent(
        event_type=payload.event_type,
        severity=payload.severity,
        affected_segment_id=payload.affected_segment_id,
        affected_geojson=affected_geojson,
        expected_end_at=payload.expected_end_at,
        source_type=payload.source_type,
        simulation_flag=payload.simulation_flag,
        notes=payload.notes,
    )
    db.add(ev)
    db.flush()

    notifs = _recompute_impacted_buses(db, ev, is_recovery=(payload.severity in ("NORMAL", "RECOVERY")))
    db.add(
        AuditLog(
            user_id=current_user.id,
            action="TRAFFIC_EVENT_CREATED",
            entity_type="traffic_event",
            entity_id=ev.id,
            event_metadata={"severity": ev.severity, "segment_id": ev.affected_segment_id},
        )
    )
    db.commit()
    db.refresh(ev)

    out = _serialize_event(db, ev)
    await ws_manager.broadcast_event(
        event_type="traffic.event.created",
        entity_type="traffic_event",
        entity_id=ev.id,
        payload=out.model_dump(mode="json"),
        source_type=ev.source_type,
        simulation_flag=ev.simulation_flag,
    )
    for n in notifs:
        await ws_manager.broadcast_event(
            event_type="notification.created",
            entity_type="notification",
            entity_id=n["id"],
            payload=n,
            source_type=ev.source_type,
            simulation_flag=n["is_simulation"],
        )
    return out


@router.put("/api/admin/traffic-events/{event_id}", response_model=TrafficEventOut)
async def update_traffic_event(
    event_id: str,
    payload: TrafficEventUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "operator")),
):
    ev = db.get(TrafficEvent, event_id)
    if not ev:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Traffic event not found")
    if payload.event_type is not None:
        ev.event_type = payload.event_type
    if payload.severity is not None:
        ev.severity = payload.severity
    if payload.expected_end_at is not None:
        ev.expected_end_at = payload.expected_end_at
    if payload.notes is not None:
        ev.notes = payload.notes

    notifs = _recompute_impacted_buses(db, ev, is_recovery=(ev.severity in ("NORMAL", "RECOVERY")))
    db.add(
        AuditLog(
            user_id=current_user.id,
            action="TRAFFIC_EVENT_UPDATED",
            entity_type="traffic_event",
            entity_id=ev.id,
            event_metadata={"severity": ev.severity},
        )
    )
    db.commit()
    db.refresh(ev)

    out = _serialize_event(db, ev)
    await ws_manager.broadcast_event(
        event_type="traffic.event.updated",
        entity_type="traffic_event",
        entity_id=ev.id,
        payload=out.model_dump(mode="json"),
        source_type=ev.source_type,
        simulation_flag=ev.simulation_flag,
    )
    for n in notifs:
        await ws_manager.broadcast_event(
            event_type="notification.created",
            entity_type="notification",
            entity_id=n["id"],
            payload=n,
            source_type=ev.source_type,
            simulation_flag=n["is_simulation"],
        )
    return out


@router.post("/api/admin/traffic-events/{event_id}/resolve", response_model=TrafficEventOut)
async def resolve_traffic_event(
    event_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "operator")),
):
    ev = db.get(TrafficEvent, event_id)
    if not ev:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Traffic event not found")
    ev.ended_at = datetime.now(timezone.utc)
    ev.severity = "RECOVERY"

    notifs = _recompute_impacted_buses(db, ev, is_recovery=True)
    db.add(
        AuditLog(
            user_id=current_user.id,
            action="TRAFFIC_EVENT_RESOLVED",
            entity_type="traffic_event",
            entity_id=ev.id,
            event_metadata={"segment_id": ev.affected_segment_id},
        )
    )
    db.commit()
    db.refresh(ev)

    out = _serialize_event(db, ev)
    await ws_manager.broadcast_event(
        event_type="traffic.event.resolved",
        entity_type="traffic_event",
        entity_id=ev.id,
        payload=out.model_dump(mode="json"),
        source_type=ev.source_type,
        simulation_flag=ev.simulation_flag,
    )
    for n in notifs:
        await ws_manager.broadcast_event(
            event_type="notification.created",
            entity_type="notification",
            entity_id=n["id"],
            payload=n,
            source_type=ev.source_type,
            simulation_flag=n["is_simulation"],
        )
    return out
