from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import require_roles
from app.database.session import get_db
from app.models.domain import (
    AuditLog,
    Bus,
    BusAssignment,
    EtaPrediction,
    GpsLocation,
    LiveBusStatus,
    Route,
    User,
)
from app.schemas.domain import (
    BusCreate,
    BusUpdate,
    GpsLocationOut,
    GpsTelemetryIn,
    LiveBusStatusOut,
)
from app.services.eta_service import compute_bus_etas
from app.services.notification_service import evaluate_delay_and_notify
from app.websocket.manager import ws_manager

router = APIRouter(tags=["Buses & GPS Telemetry"])


def _find_bus(db: Session, bus_id_or_code: str) -> Bus:
    bus = db.scalars(
        select(Bus).where(or_(Bus.id == bus_id_or_code, Bus.bus_code == bus_id_or_code))
    ).first()
    if not bus:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Bus not found")
    return bus


def serialize_live_bus(db: Session, bus: Bus) -> LiveBusStatusOut:
    settings = get_settings()
    now = datetime.now(timezone.utc)
    live: Optional[LiveBusStatus] = bus.live_status
    route: Optional[Route] = bus.assigned_route

    is_stale = False
    last_updated = None
    if live and live.last_updated_at:
        last_updated = live.last_updated_at
        if last_updated.tzinfo is None:
            last_updated = last_updated.replace(tzinfo=timezone.utc)
        age = (now - last_updated).total_seconds()
        is_stale = age > settings.GPS_STALE_THRESHOLD_SECONDS

    next_stop_name = live.next_stop.stop_name if live and live.next_stop else None
    eta_sec = None
    ref_eta_sec = None
    if live and live.next_stop_id:
        pred = db.scalars(
            select(EtaPrediction)
            .where(EtaPrediction.bus_id == bus.id, EtaPrediction.stop_id == live.next_stop_id)
            .order_by(EtaPrediction.generated_at.desc())
        ).first()
        if pred:
            p_dt = pred.predicted_arrival
            r_dt = pred.reference_arrival
            if p_dt.tzinfo is None:
                p_dt = p_dt.replace(tzinfo=timezone.utc)
            if r_dt.tzinfo is None:
                r_dt = r_dt.replace(tzinfo=timezone.utc)
            eta_sec = max(0, int((p_dt - now).total_seconds()))
            ref_eta_sec = max(0, int((r_dt - now).total_seconds()))

    op_status = live.operational_status if live else bus.operational_status
    if is_stale and op_status == "ACTIVE":
        op_status = "STALE"

    return LiveBusStatusOut(
        bus_id=bus.id,
        bus_code=bus.bus_code,
        display_name=bus.display_name,
        vehicle_type=bus.vehicle_type,
        route_id=route.id if route else None,
        route_code=route.route_code if route else None,
        route_name=route.route_name if route else None,
        direction=route.direction if route else None,
        latitude=live.latitude if live else None,
        longitude=live.longitude if live else None,
        current_speed=live.current_speed if live else 0.0,
        heading=live.heading if live else 0.0,
        next_stop_id=live.next_stop_id if live else None,
        next_stop_name=next_stop_name,
        distance_to_next_stop_m=live.distance_to_next_stop_m if live else 0.0,
        remaining_route_distance_m=live.remaining_route_distance_m if live else 0.0,
        eta_seconds=eta_sec,
        reference_eta_seconds=ref_eta_sec,
        delay_seconds=live.delay_seconds if live else 0,
        traffic_status=live.traffic_status if live else "NORMAL",
        operational_status=op_status,
        is_stale=is_stale,
        last_updated_at=last_updated,
        data_source=live.data_source if live else bus.data_mode,
        simulation_flag=live.simulation_flag if live else True,
    )


@router.get("/api/buses", response_model=list[LiveBusStatusOut])
def list_buses(
    route_code: Optional[str] = Query(default=None),
    search: Optional[str] = Query(default=None),
    status_filter: Optional[str] = Query(default=None, alias="status"),
    db: Session = Depends(get_db),
):
    buses = db.scalars(select(Bus).order_by(Bus.bus_code)).all()
    results = [serialize_live_bus(db, b) for b in buses]
    if route_code:
        rc = route_code.strip().lower()
        results = [r for r in results if r.route_code and r.route_code.lower() == rc]
    if search:
        q = search.strip().lower()
        results = [
            r
            for r in results
            if q in r.bus_code.lower()
            or q in r.display_name.lower()
            or (r.route_code and q in r.route_code.lower())
        ]
    if status_filter:
        sf = status_filter.strip().upper()
        results = [r for r in results if r.operational_status.upper() == sf]
    return results


@router.get("/api/buses/{bus_id}", response_model=LiveBusStatusOut)
def get_bus(bus_id: str, db: Session = Depends(get_db)):
    return serialize_live_bus(db, _find_bus(db, bus_id))


@router.post("/api/admin/buses", response_model=LiveBusStatusOut, status_code=status.HTTP_201_CREATED)
def create_bus(
    payload: BusCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "operator")),
):
    existing = db.scalars(select(Bus).where(Bus.bus_code == payload.bus_code)).first()
    if existing:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Bus code already exists")

    route_id = None
    if payload.assigned_route_id:
        route = db.scalars(
            select(Route).where(
                or_(Route.id == payload.assigned_route_id, Route.route_code == payload.assigned_route_id)
            )
        ).first()
        if not route:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Assigned route not found")
        route_id = route.id

    bus = Bus(
        bus_code=payload.bus_code,
        display_name=payload.display_name,
        vehicle_type=payload.vehicle_type,
        assigned_route_id=route_id,
        operational_status=payload.operational_status,
        data_mode=payload.data_mode,
    )
    db.add(bus)
    db.flush()
    if route_id:
        db.add(BusAssignment(bus_id=bus.id, route_id=route_id))
    db.add(
        AuditLog(
            user_id=current_user.id,
            action="BUS_CREATED",
            entity_type="bus",
            entity_id=bus.id,
            event_metadata={"bus_code": bus.bus_code},
        )
    )
    db.commit()
    db.refresh(bus)
    return serialize_live_bus(db, bus)


@router.put("/api/admin/buses/{bus_id}", response_model=LiveBusStatusOut)
def update_bus(
    bus_id: str,
    payload: BusUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "operator")),
):
    bus = _find_bus(db, bus_id)
    if payload.display_name is not None:
        bus.display_name = payload.display_name
    if payload.vehicle_type is not None:
        bus.vehicle_type = payload.vehicle_type
    if payload.operational_status is not None:
        bus.operational_status = payload.operational_status
        if bus.live_status:
            bus.live_status.operational_status = payload.operational_status
    if payload.data_mode is not None:
        bus.data_mode = payload.data_mode

    if payload.assigned_route_id is not None:
        route = db.scalars(
            select(Route).where(
                or_(Route.id == payload.assigned_route_id, Route.route_code == payload.assigned_route_id)
            )
        ).first()
        if not route:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Route not found")
        if bus.assigned_route_id != route.id:
            open_assign = db.scalars(
                select(BusAssignment).where(
                    BusAssignment.bus_id == bus.id, BusAssignment.unassigned_at.is_(None)
                )
            ).all()
            for oa in open_assign:
                oa.unassigned_at = datetime.now(timezone.utc)
            bus.assigned_route_id = route.id
            db.add(BusAssignment(bus_id=bus.id, route_id=route.id))

    db.add(
        AuditLog(
            user_id=current_user.id,
            action="BUS_UPDATED",
            entity_type="bus",
            entity_id=bus.id,
            event_metadata={"bus_code": bus.bus_code},
        )
    )
    db.commit()
    db.refresh(bus)
    return serialize_live_bus(db, bus)


@router.post("/api/telemetry/gps")
async def ingest_gps(payload: GpsTelemetryIn, db: Session = Depends(get_db)):
    bus = _find_bus(db, payload.bus_id)
    route_id = bus.assigned_route_id
    if payload.route_id:
        route = db.scalars(
            select(Route).where(or_(Route.id == payload.route_id, Route.route_code == payload.route_id))
        ).first()
        if not route:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Route not found")
        route_id = route.id

    now = datetime.now(timezone.utc)
    rec_ts = payload.timestamp
    if rec_ts.tzinfo is None:
        rec_ts = rec_ts.replace(tzinfo=timezone.utc)

    # Deduplicate identical timestamp telemetry
    dup = db.scalars(
        select(GpsLocation).where(GpsLocation.bus_id == bus.id, GpsLocation.recorded_at == rec_ts)
    ).first()
    if dup:
        return {"status": "duplicate_ignored", "bus_code": bus.bus_code}

    loc = GpsLocation(
        bus_id=bus.id,
        route_id=route_id,
        latitude=payload.latitude,
        longitude=payload.longitude,
        speed_kmh=payload.speed_kmh,
        heading=payload.heading,
        recorded_at=rec_ts,
        received_at=now,
        source_type=payload.source_type,
        simulation_flag=payload.simulation_flag,
    )
    db.add(loc)

    live = bus.live_status
    if live is None:
        live = LiveBusStatus(
            bus_id=bus.id,
            latitude=payload.latitude,
            longitude=payload.longitude,
            current_speed=payload.speed_kmh,
            heading=payload.heading,
            last_updated_at=now,
            operational_status="ACTIVE",
            data_source=payload.source_type,
            simulation_flag=payload.simulation_flag,
        )
        db.add(live)
    else:
        live.latitude = payload.latitude
        live.longitude = payload.longitude
        live.current_speed = payload.speed_kmh
        live.heading = payload.heading
        live.last_updated_at = now
        live.operational_status = "ACTIVE"
        live.data_source = payload.source_type
        live.simulation_flag = payload.simulation_flag

    bus.operational_status = "ACTIVE"
    db.flush()

    eta_summary = compute_bus_etas(db, bus, live, now=now, persist=True)
    created_notifs = evaluate_delay_and_notify(
        db,
        bus=bus,
        route=bus.assigned_route,
        eta_summary=eta_summary,
        is_simulation=payload.simulation_flag,
    )
    db.commit()
    db.refresh(bus)

    serialized = serialize_live_bus(db, bus).model_dump(mode="json")
    await ws_manager.broadcast_event(
        event_type="bus.location.updated",
        entity_type="bus",
        entity_id=bus.bus_code,
        payload=serialized,
        source_type=payload.source_type,
        simulation_flag=payload.simulation_flag,
    )
    await ws_manager.broadcast_event(
        event_type="bus.eta.updated",
        entity_type="bus",
        entity_id=bus.bus_code,
        payload={
            "bus_code": bus.bus_code,
            "route_code": bus.assigned_route.route_code if bus.assigned_route else None,
            "next_stop_name": eta_summary.get("next_stop_name"),
            "next_eta_seconds": eta_summary.get("next_eta_seconds"),
            "delay_seconds": eta_summary.get("max_delay_seconds", 0),
            "traffic_status": eta_summary.get("traffic_status", "NORMAL"),
        },
        source_type=payload.source_type,
        simulation_flag=payload.simulation_flag,
    )

    if eta_summary.get("max_delay_seconds", 0) >= get_settings().ETA_DELAY_THRESHOLD:
        await ws_manager.broadcast_event(
            event_type="bus.delay.detected",
            entity_type="bus",
            entity_id=bus.bus_code,
            payload={
                "bus_code": bus.bus_code,
                "route_code": bus.assigned_route.route_code if bus.assigned_route else None,
                "delay_seconds": eta_summary["max_delay_seconds"],
                "traffic_status": eta_summary["traffic_status"],
            },
            source_type=payload.source_type,
            simulation_flag=payload.simulation_flag,
        )

    for notif in created_notifs:
        await ws_manager.broadcast_event(
            event_type="notification.created",
            entity_type="notification",
            entity_id=notif.id,
            payload={
                "id": notif.id,
                "title": notif.title,
                "message": notif.message,
                "notification_type": notif.notification_type,
                "bus_code": bus.bus_code,
                "is_simulation": notif.is_simulation,
            },
            source_type=payload.source_type,
            simulation_flag=notif.is_simulation,
        )

    return {"status": "accepted", "bus": serialized}


@router.get("/api/buses/{bus_id}/location", response_model=LiveBusStatusOut)
def get_bus_location(bus_id: str, db: Session = Depends(get_db)):
    return serialize_live_bus(db, _find_bus(db, bus_id))


@router.get("/api/buses/{bus_id}/history", response_model=list[GpsLocationOut])
def get_bus_history(
    bus_id: str,
    limit: int = Query(default=100, ge=1, le=1000),
    db: Session = Depends(get_db),
):
    bus = _find_bus(db, bus_id)
    rows = db.scalars(
        select(GpsLocation)
        .where(GpsLocation.bus_id == bus.id)
        .order_by(GpsLocation.recorded_at.desc())
        .limit(limit)
    ).all()
    return [GpsLocationOut.model_validate(r) for r in rows]
