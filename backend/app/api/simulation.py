from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import require_roles
from app.database.session import get_db
from app.models.domain import AuditLog, Bus, GpsLocation, Route, SimulationScenario, User
from app.schemas.domain import (
    DemoScenarioTriggerRequest,
    SimulationStartRequest,
    SimulationStateOut,
)
from app.services.simulation_manager import sim_manager
from app.websocket.manager import ws_manager

router = APIRouter(tags=["Simulation & Conference Demo"])


@router.get("/api/simulations/status", response_model=SimulationStateOut)
def get_public_simulation_status(db: Session = Depends(get_db)):
    state = sim_manager.get_state()
    active_count = db.scalars(
        select(Bus).where(Bus.data_mode == "SIMULATED_GPS", Bus.operational_status == "ACTIVE")
    ).all()
    state["active_simulated_buses"] = len(active_count)
    return SimulationStateOut(**state)


@router.get("/api/simulations/telemetry/recent")
def get_recent_simulation_telemetry(
    limit: int = Query(default=25, ge=1, le=50),
    db: Session = Depends(get_db),
) -> list[dict[str, Any]]:
    rows = db.scalars(
        select(GpsLocation).order_by(GpsLocation.received_at.desc()).limit(limit)
    ).all()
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


@router.get("/api/admin/simulations")
def get_admin_simulations(
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("admin", "operator")),
) -> dict[str, Any]:
    scenarios = db.scalars(select(SimulationScenario).order_by(SimulationScenario.scenario_name)).all()
    return {
        "runtime": sim_manager.get_state(),
        "saved_scenarios": [
            {
                "id": s.id,
                "scenario_name": s.scenario_name,
                "configuration": s.scenario_configuration,
                "status": s.status,
                "created_at": s.created_at,
            }
            for s in scenarios
        ],
    }


@router.post("/api/admin/simulations/start", response_model=SimulationStateOut)
async def start_simulation(
    payload: SimulationStartRequest = SimulationStartRequest(),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "operator")),
):
    sim_manager.speed_multiplier = payload.speed_multiplier
    sim_manager.status = "RUNNING"
    if payload.scenario_name:
        sim_manager.active_scenario = payload.scenario_name
    sim_manager.updated_at = datetime.now(timezone.utc)
    sim_manager.start_background_loop()

    db.add(
        AuditLog(
            user_id=current_user.id,
            action="SIMULATION_STARTED",
            entity_type="simulation",
            entity_id="default",
            event_metadata={"speed": payload.speed_multiplier},
        )
    )
    db.commit()
    await ws_manager.broadcast_event(
        "simulation.started", "simulation", "default", sim_manager.get_state(), "SIMULATED_GPS", True
    )
    return SimulationStateOut(**sim_manager.get_state())


@router.post("/api/admin/simulations/pause", response_model=SimulationStateOut)
async def pause_simulation(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "operator")),
):
    sim_manager.status = "PAUSED"
    sim_manager.updated_at = datetime.now(timezone.utc)
    db.add(
        AuditLog(
            user_id=current_user.id,
            action="SIMULATION_PAUSED",
            entity_type="simulation",
            entity_id="default",
            event_metadata={},
        )
    )
    db.commit()
    await ws_manager.broadcast_event(
        "simulation.paused", "simulation", "default", sim_manager.get_state(), "SIMULATED_GPS", True
    )
    return SimulationStateOut(**sim_manager.get_state())


@router.post("/api/admin/simulations/resume", response_model=SimulationStateOut)
async def resume_simulation(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "operator")),
):
    sim_manager.status = "RUNNING"
    sim_manager.updated_at = datetime.now(timezone.utc)
    sim_manager.start_background_loop()
    db.add(
        AuditLog(
            user_id=current_user.id,
            action="SIMULATION_RESUMED",
            entity_type="simulation",
            entity_id="default",
            event_metadata={},
        )
    )
    db.commit()
    await ws_manager.broadcast_event(
        "simulation.started", "simulation", "default", sim_manager.get_state(), "SIMULATED_GPS", True
    )
    return SimulationStateOut(**sim_manager.get_state())


@router.post("/api/admin/simulations/reset", response_model=SimulationStateOut)
async def reset_simulation(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "operator")),
):
    sim_manager.speed_multiplier = 1.0
    sim_manager.active_scenario = "SCENARIO_1_NORMAL"
    sim_manager.reset_positions(db)
    db.add(
        AuditLog(
            user_id=current_user.id,
            action="SIMULATION_RESET",
            entity_type="simulation",
            entity_id="default",
            event_metadata={},
        )
    )
    db.commit()
    await ws_manager.broadcast_event(
        "simulation.completed", "simulation", "default", sim_manager.get_state(), "SIMULATED_GPS", True
    )
    return SimulationStateOut(**sim_manager.get_state())


@router.post("/api/admin/simulations/scenario")
async def run_demo_scenario(
    payload: DemoScenarioTriggerRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "operator")),
) -> dict[str, Any]:
    result = await sim_manager.trigger_conference_scenario(
        db=db,
        scenario_id=payload.scenario_id,
        bus_code=payload.bus_code or "MY-102",
        segment_id=payload.segment_id,
    )
    db.add(
        AuditLog(
            user_id=current_user.id,
            action="CONFERENCE_SCENARIO_TRIGGERED",
            entity_type="simulation_scenario",
            entity_id=payload.scenario_id,
            event_metadata=result,
        )
    )
    db.commit()
    return result
