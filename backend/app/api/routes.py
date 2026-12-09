from datetime import datetime, timezone
from typing import Any, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.core.security import require_roles
from app.database.session import get_db
from app.models.domain import (
    AuditLog,
    Bus,
    BusStop,
    EtaPrediction,
    LiveBusStatus,
    Route,
    RouteStop,
    User,
)
from app.schemas.domain import (
    BusStopCreate,
    BusStopOut,
    RouteCreate,
    RouteOut,
    RouteStopOut,
    RouteUpdate,
)
from app.services.geo import haversine_m

router = APIRouter(tags=["Routes & Stops"])


def _serialize_route(db: Session, route: Route) -> RouteOut:
    stops = [
        RouteStopOut(
            id=rs.id,
            stop_id=rs.stop_id,
            stop_code=rs.stop.stop_code,
            stop_name=rs.stop.stop_name,
            latitude=rs.stop.latitude,
            longitude=rs.stop.longitude,
            landmark=rs.stop.landmark,
            stop_sequence=rs.stop_sequence,
            dwell_time_seconds=rs.dwell_time_seconds,
            distance_from_start_m=rs.distance_from_start_m,
        )
        for rs in sorted(route.route_stops, key=lambda x: x.stop_sequence)
    ]
    assigned_buses = [b.bus_code for b in route.buses]
    return RouteOut(
        id=route.id,
        route_code=route.route_code,
        route_name=route.route_name,
        direction=route.direction,
        route_geojson=route.route_geojson,
        total_distance=route.total_distance,
        estimated_duration=route.estimated_duration,
        source_type=route.source_type,
        verification_status=route.verification_status,
        is_active=route.is_active,
        stops=stops,
        assigned_buses=assigned_buses,
    )


def _find_route(db: Session, route_id_or_code: str) -> Route:
    route = db.scalars(
        select(Route).where(or_(Route.id == route_id_or_code, Route.route_code == route_id_or_code))
    ).first()
    if not route:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Route not found")
    return route


def _find_stop(db: Session, stop_id_or_code: str) -> BusStop:
    stop = db.scalars(
        select(BusStop).where(or_(BusStop.id == stop_id_or_code, BusStop.stop_code == stop_id_or_code))
    ).first()
    if not stop:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Bus stop not found")
    return stop


@router.get("/api/routes", response_model=list[RouteOut])
def list_routes(
    search: Optional[str] = Query(default=None),
    active_only: bool = Query(default=True),
    db: Session = Depends(get_db),
):
    stmt = select(Route)
    if active_only:
        stmt = stmt.where(Route.is_active.is_(True))
    routes = db.scalars(stmt.order_by(Route.route_code)).all()
    if search:
        q = search.strip().lower()
        routes = [
            r
            for r in routes
            if q in r.route_code.lower()
            or q in r.route_name.lower()
            or any(q in rs.stop.stop_name.lower() for rs in r.route_stops)
        ]
    return [_serialize_route(db, r) for r in routes]


@router.get("/api/routes/{route_id}", response_model=RouteOut)
def get_route(route_id: str, db: Session = Depends(get_db)):
    return _serialize_route(db, _find_route(db, route_id))


@router.post("/api/admin/routes", response_model=RouteOut, status_code=status.HTTP_201_CREATED)
def create_route(
    payload: RouteCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "operator")),
):
    existing = db.scalars(select(Route).where(Route.route_code == payload.route_code)).first()
    if existing:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Route code already exists")

    route = Route(
        route_code=payload.route_code,
        route_name=payload.route_name,
        direction=payload.direction,
        route_geojson=payload.route_geojson,
        total_distance=payload.total_distance,
        estimated_duration=payload.estimated_duration,
        source_type=payload.source_type,
        verification_status=payload.verification_status,
        is_active=payload.is_active,
    )
    db.add(route)
    db.flush()

    for rs in payload.stops:
        stop = _find_stop(db, rs.stop_id)
        db.add(
            RouteStop(
                route_id=route.id,
                stop_id=stop.id,
                stop_sequence=rs.stop_sequence,
                dwell_time_seconds=rs.dwell_time_seconds,
                distance_from_start_m=rs.distance_from_start_m,
            )
        )

    db.add(
        AuditLog(
            user_id=current_user.id,
            action="ROUTE_CREATED",
            entity_type="route",
            entity_id=route.id,
            event_metadata={"route_code": route.route_code},
        )
    )
    db.commit()
    db.refresh(route)
    return _serialize_route(db, route)


@router.put("/api/admin/routes/{route_id}", response_model=RouteOut)
def update_route(
    route_id: str,
    payload: RouteUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "operator")),
):
    route = _find_route(db, route_id)
    if payload.route_name is not None:
        route.route_name = payload.route_name
    if payload.direction is not None:
        route.direction = payload.direction
    if payload.route_geojson is not None:
        route.route_geojson = payload.route_geojson
    if payload.total_distance is not None:
        route.total_distance = payload.total_distance
    if payload.estimated_duration is not None:
        route.estimated_duration = payload.estimated_duration
    if payload.is_active is not None:
        route.is_active = payload.is_active

    if payload.stops is not None:
        for existing_rs in list(route.route_stops):
            db.delete(existing_rs)
        db.flush()
        for rs in payload.stops:
            stop = _find_stop(db, rs.stop_id)
            db.add(
                RouteStop(
                    route_id=route.id,
                    stop_id=stop.id,
                    stop_sequence=rs.stop_sequence,
                    dwell_time_seconds=rs.dwell_time_seconds,
                    distance_from_start_m=rs.distance_from_start_m,
                )
            )

    db.add(
        AuditLog(
            user_id=current_user.id,
            action="ROUTE_UPDATED",
            entity_type="route",
            entity_id=route.id,
            event_metadata={"route_code": route.route_code},
        )
    )
    db.commit()
    db.refresh(route)
    return _serialize_route(db, route)


@router.get("/api/stops", response_model=list[BusStopOut])
def list_stops(
    search: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
):
    stops = db.scalars(select(BusStop).where(BusStop.is_active.is_(True)).order_by(BusStop.stop_name)).all()
    if search:
        q = search.strip().lower()
        stops = [
            s
            for s in stops
            if q in s.stop_name.lower() or q in s.stop_code.lower() or (s.landmark and q in s.landmark.lower())
        ]
    return [BusStopOut.model_validate(s) for s in stops]


@router.get("/api/stops/nearby")
def get_nearby_stops(
    lat: float = Query(ge=11.5, le=13.5),
    lon: float = Query(ge=75.5, le=77.8),
    radius_m: float = Query(default=2500.0, ge=100.0, le=20000.0),
    db: Session = Depends(get_db),
) -> list[dict[str, Any]]:
    stops = db.scalars(select(BusStop).where(BusStop.is_active.is_(True))).all()
    results = []
    for s in stops:
        dist = haversine_m(lat, lon, s.latitude, s.longitude)
        if dist <= radius_m:
            results.append(
                {
                    "id": s.id,
                    "stop_code": s.stop_code,
                    "stop_name": s.stop_name,
                    "latitude": s.latitude,
                    "longitude": s.longitude,
                    "landmark": s.landmark,
                    "source_type": s.source_type,
                    "verification_status": s.verification_status,
                    "distance_m": round(dist, 1),
                }
            )
    results.sort(key=lambda x: x["distance_m"])
    return results


@router.get("/api/stops/{stop_id}")
def get_stop_detail(stop_id: str, db: Session = Depends(get_db)) -> dict[str, Any]:
    stop = _find_stop(db, stop_id)
    now = datetime.now(timezone.utc)
    route_links = db.scalars(select(RouteStop).where(RouteStop.stop_id == stop.id)).all()
    routes_serving = []
    approaching_buses = []

    for rl in route_links:
        route = rl.route
        routes_serving.append(
            {
                "route_id": route.id,
                "route_code": route.route_code,
                "route_name": route.route_name,
                "stop_sequence": rl.stop_sequence,
            }
        )
        for bus in route.buses:
            live: Optional[LiveBusStatus] = bus.live_status
            latest_pred = db.scalars(
                select(EtaPrediction)
                .where(EtaPrediction.bus_id == bus.id, EtaPrediction.stop_id == stop.id)
                .order_by(EtaPrediction.generated_at.desc())
            ).first()
            eta_sec = None
            delay_sec = 0
            predicted_arrival = None
            if latest_pred:
                pred_dt = latest_pred.predicted_arrival
                if pred_dt.tzinfo is None:
                    pred_dt = pred_dt.replace(tzinfo=timezone.utc)
                eta_sec = max(0, int((pred_dt - now).total_seconds()))
                delay_sec = latest_pred.delay_seconds
                predicted_arrival = pred_dt
            approaching_buses.append(
                {
                    "bus_id": bus.id,
                    "bus_code": bus.bus_code,
                    "display_name": bus.display_name,
                    "route_id": route.id,
                    "route_code": route.route_code,
                    "route_name": route.route_name,
                    "current_speed_kmh": live.current_speed if live else 0.0,
                    "traffic_status": live.traffic_status if live else "NORMAL",
                    "operational_status": live.operational_status if live else bus.operational_status,
                    "eta_seconds": eta_sec,
                    "delay_seconds": delay_sec,
                    "predicted_arrival": predicted_arrival,
                    "data_source": live.data_source if live else bus.data_mode,
                    "simulation_flag": live.simulation_flag if live else True,
                }
            )

    return {
        "stop": BusStopOut.model_validate(stop),
        "routes": routes_serving,
        "approaching_buses": approaching_buses,
    }


@router.post("/api/admin/stops", response_model=BusStopOut, status_code=status.HTTP_201_CREATED)
def create_stop(
    payload: BusStopCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "operator")),
):
    existing = db.scalars(select(BusStop).where(BusStop.stop_code == payload.stop_code)).first()
    if existing:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Stop code already exists")
    stop = BusStop(**payload.model_dump())
    db.add(stop)
    db.flush()
    db.add(
        AuditLog(
            user_id=current_user.id,
            action="STOP_CREATED",
            entity_type="bus_stop",
            entity_id=stop.id,
            event_metadata={"stop_code": stop.stop_code},
        )
    )
    db.commit()
    db.refresh(stop)
    return BusStopOut.model_validate(stop)
