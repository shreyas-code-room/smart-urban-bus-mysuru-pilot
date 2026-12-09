"""
Module 3 – V2I Communication & Transit Signal Priority (TSP) Simulation Engine.
Simulates roadside unit (RSU) detection, priority requests, rule-based approvals/rejections,
and traffic signal phase transitions along Mysuru corridors.
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.domain import Bus
from app.models.subsystems import Junction, TrafficSignal, V2IEvent, V2IRequest
from app.services.event_bus import emit_simulation_event
from app.services.geo import haversine_m


async def request_and_evaluate_tsp(
    db: Session,
    *,
    bus: Bus,
    junction: Junction,
    auto_decide: bool = True,
    force_decision: Optional[str] = None,
    scenario_id: Optional[str] = None,
) -> dict[str, Any]:
    route_code = bus.assigned_route.route_code if bus.assigned_route else None
    now = datetime.now(timezone.utc)

    signal = db.scalars(
        select(TrafficSignal).where(TrafficSignal.junction_id == junction.id)
    ).first()
    if not signal:
        signal = TrafficSignal(junction_id=junction.id, current_phase="GREEN_MAIN", phase_duration_s=30)
        db.add(signal)
        db.flush()

    approach_ev = V2IEvent(
        junction_id=junction.id,
        bus_code=bus.bus_code,
        event_type="v2i.bus.approaching",
        message=f"[V2I SIMULATION] {bus.bus_code} approaching {junction.name} (RSU {junction.rsu_id}).",
        signal_phase=signal.current_phase,
        scenario_id=scenario_id,
    )
    db.add(approach_ev)

    req = V2IRequest(
        junction_id=junction.id,
        bus_id=bus.id,
        bus_code=bus.bus_code,
        route_code=route_code,
        request_type="TRANSIT_SIGNAL_PRIORITY",
        status="REQUESTED",
        scenario_id=scenario_id,
        requested_at=now,
    )
    db.add(req)
    db.flush()

    await emit_simulation_event(
        db,
        event_type="v2i.priority.requested",
        entity_type="bus",
        entity_id=bus.bus_code,
        severity="INFO",
        source_type="SIMULATED_V2I",
        simulation_flag=True,
        scenario_id=scenario_id,
        payload={
            "request_id": req.id,
            "junction_code": junction.junction_code,
            "junction_name": junction.name,
            "bus_code": bus.bus_code,
            "priority": "REQUESTED",
        },
        commit=False,
    )

    if auto_decide:
        await decide_v2i_request(
            db,
            req=req,
            junction=junction,
            signal=signal,
            decision=force_decision,
            scenario_id=scenario_id,
        )
    else:
        db.commit()

    db.refresh(req)
    db.refresh(signal)
    return {"request": req, "signal": signal, "junction": junction}


async def decide_v2i_request(
    db: Session,
    *,
    req: V2IRequest,
    junction: Junction,
    signal: TrafficSignal,
    decision: Optional[str] = None,
    scenario_id: Optional[str] = None,
) -> V2IRequest:
    now = datetime.now(timezone.utc)
    if decision is None:
        # Rule: approve if not already holding conflicting priority; reject if saturated
        decision = "APPROVED" if not signal.priority_active else "REJECTED"

    req.status = decision
    req.decided_at = now
    if decision == "APPROVED":
        req.eta_gain_seconds = 35
        req.reason = f"TSP green extension granted by {junction.rsu_id} (estimated -35s junction delay)."
        signal.current_phase = "PRIORITY_TRANSIT"
        signal.priority_active = True
        signal.last_changed_at = now
        ev_type = "v2i.priority.approved"
    else:
        req.eta_gain_seconds = 0
        req.reason = f"TSP request rejected by {junction.rsu_id}: opposing phase saturation."
        ev_type = "v2i.priority.rejected"

    db.add(
        V2IEvent(
            junction_id=junction.id,
            bus_code=req.bus_code,
            event_type=ev_type,
            message=f"[V2I SIMULATION] {req.bus_code} @ {junction.name}: {decision}. {req.reason}",
            signal_phase=signal.current_phase,
            scenario_id=scenario_id or req.scenario_id,
        )
    )
    db.flush()

    await emit_simulation_event(
        db,
        event_type=ev_type,
        entity_type="junction",
        entity_id=junction.junction_code,
        severity="INFO",
        source_type="SIMULATED_V2I",
        simulation_flag=True,
        scenario_id=scenario_id or req.scenario_id,
        payload={
            "request_id": req.id,
            "junction_code": junction.junction_code,
            "bus_code": req.bus_code,
            "status": decision,
            "signal_phase": signal.current_phase,
            "eta_gain_seconds": req.eta_gain_seconds,
        },
        commit=False,
    )

    if decision == "APPROVED":
        await emit_simulation_event(
            db,
            event_type="v2i.signal.phase.changed",
            entity_type="junction",
            entity_id=junction.junction_code,
            severity="INFO",
            source_type="SIMULATED_V2I",
            simulation_flag=True,
            scenario_id=scenario_id or req.scenario_id,
            payload={
                "junction_code": junction.junction_code,
                "signal_phase": signal.current_phase,
                "priority_active": signal.priority_active,
            },
            commit=True,
        )
    else:
        db.commit()

    return req


async def evaluate_bus_junction_proximity(
    db: Session,
    bus: Bus,
    lat: float,
    lon: float,
) -> None:
    """Called during 15s simulation tick to detect junction approach for V2I."""
    junctions = db.scalars(select(Junction).where(Junction.is_active.is_(True))).all()
    for j in junctions:
        dist = haversine_m(lat, lon, j.latitude, j.longitude)
        if dist <= 260.0:
            # Avoid spamming duplicate requests for the same bus & junction within 90s
            recent = db.scalars(
                select(V2IRequest)
                .where(V2IRequest.bus_id == bus.id, V2IRequest.junction_id == j.id)
                .order_by(V2IRequest.requested_at.desc())
            ).first()
            if recent:
                ts = recent.requested_at
                if ts.tzinfo is None:
                    ts = ts.replace(tzinfo=timezone.utc)
                if (datetime.now(timezone.utc) - ts).total_seconds() < 90:
                    continue
            await request_and_evaluate_tsp(db, bus=bus, junction=j, auto_decide=True)
