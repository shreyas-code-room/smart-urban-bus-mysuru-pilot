from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.models.domain import Bus, Route
from app.schemas.domain import BusEtaSummaryOut
from app.services.eta_service import compute_bus_etas

router = APIRouter(tags=["ETA & AI Prediction"])


@router.get("/api/buses/{bus_id}/eta", response_model=BusEtaSummaryOut)
def get_bus_eta(bus_id: str, db: Session = Depends(get_db)):
    bus = db.scalars(select(Bus).where(or_(Bus.id == bus_id, Bus.bus_code == bus_id))).first()
    if not bus:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Bus not found")
    summary = compute_bus_etas(db, bus, bus.live_status, persist=False)
    return BusEtaSummaryOut(
        bus_id=summary["bus_id"],
        bus_code=summary["bus_code"],
        route_id=summary["route_id"],
        route_code=summary["route_code"],
        current_speed_kmh=summary["current_speed_kmh"],
        traffic_status=summary["traffic_status"],
        simulation_flag=summary["simulation_flag"],
        stops=summary["stops"],
    )


@router.get("/api/routes/{route_id}/etas")
def get_route_etas(route_id: str, db: Session = Depends(get_db)) -> dict[str, Any]:
    route = db.scalars(select(Route).where(or_(Route.id == route_id, Route.route_code == route_id))).first()
    if not route:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Route not found")
    bus_etas = [compute_bus_etas(db, b, b.live_status, persist=False) for b in route.buses]
    return {
        "route_id": route.id,
        "route_code": route.route_code,
        "route_name": route.route_name,
        "source_type": route.source_type,
        "buses": bus_etas,
    }
