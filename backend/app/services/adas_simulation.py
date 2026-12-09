"""
Module 2 – ADAS Safety Simulation Engine (`backend/app/services/adas_simulation.py`).
Generates configurable simulated safety alerts (AEBS, pedestrian, cyclist, blind-spot,
lane-departure, drowsiness, moving-off) for demonstration buses.
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.domain import Bus
from app.models.subsystems import AdasEvent
from app.services.event_bus import emit_simulation_event

ADAS_CATALOG: dict[str, tuple[str, str]] = {
    "PEDESTRIAN_DETECTED": ("HIGH", "Simulated ADAS: Pedestrian detected in forward corridor."),
    "CYCLIST_DETECTED": ("HIGH", "Simulated ADAS: Cyclist detected near bus corridor."),
    "BLIND_SPOT_OCCUPIED": ("HIGH", "Simulated ADAS: Blind-spot vehicle/two-wheeler warning."),
    "LANE_DEPARTURE": ("MEDIUM", "Simulated ADAS: Unintended lane-departure warning."),
    "DRIVER_DROWSINESS": ("HIGH", "Simulated ADAS: Driver drowsiness / fatigue alert."),
    "DRIVER_ATTENTION_WARNING": ("MEDIUM", "Simulated ADAS: Driver attention warning."),
    "MOVING_OFF_OBSTACLE": ("HIGH", "Simulated ADAS: Moving-off front obstacle warning."),
    "AEBS_EMERGENCY_BRAKING": ("CRITICAL", "Simulated ADAS: Automatic Emergency Braking System activated."),
}


async def trigger_adas_event(
    db: Session,
    *,
    bus: Bus,
    event_type: str = "PEDESTRIAN_DETECTED",
    severity_override: Optional[str] = None,
    message_override: Optional[str] = None,
    scenario_id: Optional[str] = None,
) -> AdasEvent:
    default_sev, default_msg = ADAS_CATALOG.get(
        event_type, ("MEDIUM", f"Simulated ADAS warning: {event_type}")
    )
    severity = severity_override or default_sev
    msg = message_override or f"[ADAS SIMULATION] {bus.bus_code}: {default_msg}"
    live = bus.live_status

    ev = AdasEvent(
        bus_id=bus.id,
        bus_code=bus.bus_code,
        event_type=event_type,
        severity=severity,
        warning_message=msg,
        latitude=live.latitude if live else None,
        longitude=live.longitude if live else None,
        speed_kmh=live.current_speed if live else 0.0,
        status="ACTIVE",
        source_type="SIMULATED_ADAS",
        simulation_flag=True,
        scenario_id=scenario_id,
        event_metadata={"route_code": bus.assigned_route.route_code if bus.assigned_route else None},
    )
    db.add(ev)
    db.flush()

    ws_type = "adas.emergency.detected" if severity == "CRITICAL" else "adas.warning.created"
    await emit_simulation_event(
        db,
        event_type=ws_type,
        entity_type="bus",
        entity_id=bus.bus_code,
        severity=severity,
        source_type="SIMULATED_ADAS",
        simulation_flag=True,
        scenario_id=scenario_id,
        payload={
            "adas_event_id": ev.id,
            "bus_code": bus.bus_code,
            "adas_event_type": ev.event_type,
            "severity": ev.severity,
            "warning_message": ev.warning_message,
            "status": ev.status,
        },
        commit=True,
    )
    db.refresh(ev)
    return ev


async def resolve_adas_event(
    db: Session,
    event_id: str,
    scenario_id: Optional[str] = None,
) -> Optional[AdasEvent]:
    ev = db.get(AdasEvent, event_id)
    if not ev:
        return None
    if ev.status == "RESOLVED":
        return ev
    ev.status = "RESOLVED"
    ev.resolved_at = datetime.now(timezone.utc)

    await emit_simulation_event(
        db,
        event_type="adas.event.resolved",
        entity_type="bus",
        entity_id=ev.bus_code,
        severity=ev.severity,
        source_type="SIMULATED_ADAS",
        simulation_flag=True,
        scenario_id=scenario_id or ev.scenario_id,
        payload={
            "adas_event_id": ev.id,
            "bus_code": ev.bus_code,
            "adas_event_type": ev.event_type,
            "status": "RESOLVED",
        },
        commit=True,
    )
    db.refresh(ev)
    return ev
