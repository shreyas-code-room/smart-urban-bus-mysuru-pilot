"""
Module 4 – Dynamic & Opportunity EV Charging Simulation Engine.
Tracks simulated battery state-of-charge, range, charging-zone entry detection,
and opportunity/terminal charging sessions.
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.domain import Bus
from app.models.subsystems import (
    BusBatteryStatus,
    ChargingSession,
    ChargingZone,
    EnergyRecord,
)
from app.services.event_bus import emit_simulation_event
from app.services.geo import haversine_m

CONSUMPTION_KWH_PER_KM = 1.25


def ensure_battery_status(db: Session, bus: Bus, default_pct: float = 78.0) -> BusBatteryStatus:
    bat = db.get(BusBatteryStatus, bus.id)
    if not bat:
        cap = 220.0
        bat = BusBatteryStatus(
            bus_id=bus.id,
            bus_code=bus.bus_code,
            battery_pct=default_pct,
            capacity_kwh=cap,
            estimated_range_km=round((default_pct / 100.0) * (cap / CONSUMPTION_KWH_PER_KM), 1),
            charging_state="DISCHARGING",
        )
        db.add(bat)
        db.flush()
    return bat


async def update_bus_energy_and_charging(
    db: Session,
    *,
    bus: Bus,
    lat: float,
    lon: float,
    distance_moved_m: float,
    dt_seconds: float,
    scenario_id: Optional[str] = None,
) -> BusBatteryStatus:
    now = datetime.now(timezone.utc)
    bat = ensure_battery_status(db, bus)

    zones = db.scalars(select(ChargingZone).where(ChargingZone.is_active.is_(True))).all()
    in_zone: Optional[ChargingZone] = None
    for z in zones:
        if haversine_m(lat, lon, z.latitude, z.longitude) <= z.radius_m:
            in_zone = z
            break

    consumed_kwh = round((max(0.0, distance_moved_m) / 1000.0) * CONSUMPTION_KWH_PER_KM, 3)
    charged_kwh = 0.0

    active_session = db.scalars(
        select(ChargingSession)
        .where(ChargingSession.bus_id == bus.id, ChargingSession.status == "ACTIVE")
        .order_by(ChargingSession.started_at.desc())
    ).first()

    if in_zone and bat.battery_pct < 96.0:
        # Opportunity / dynamic charging active inside zone
        charged_kwh = round((in_zone.power_kw * (dt_seconds / 3600.0)), 3)
        delta_pct = (charged_kwh / bat.capacity_kwh) * 100.0
        bat.battery_pct = min(98.0, round(bat.battery_pct + delta_pct, 2))
        bat.charging_state = "CHARGING"
        bat.active_zone_id = in_zone.id

        if not active_session:
            active_session = ChargingSession(
                bus_id=bus.id,
                bus_code=bus.bus_code,
                zone_id=in_zone.id,
                zone_code=in_zone.zone_code,
                charging_type=in_zone.charging_type,
                power_kw=in_zone.power_kw,
                start_battery_pct=bat.battery_pct,
                current_battery_pct=bat.battery_pct,
                energy_delivered_kwh=charged_kwh,
                duration_seconds=int(round(dt_seconds)),
                status="ACTIVE",
                started_at=now,
                scenario_id=scenario_id,
            )
            db.add(active_session)
            db.flush()
            await emit_simulation_event(
                db,
                event_type="ev.charging.started",
                entity_type="bus",
                entity_id=bus.bus_code,
                severity="INFO",
                source_type="SIMULATED_EV",
                simulation_flag=True,
                scenario_id=scenario_id,
                payload={
                    "session_id": active_session.id,
                    "bus_code": bus.bus_code,
                    "zone_code": in_zone.zone_code,
                    "zone_name": in_zone.name,
                    "power_kw": in_zone.power_kw,
                    "battery_pct": bat.battery_pct,
                },
                commit=False,
            )
        else:
            active_session.current_battery_pct = bat.battery_pct
            active_session.energy_delivered_kwh = round(
                active_session.energy_delivered_kwh + charged_kwh, 3
            )
            active_session.duration_seconds += int(round(dt_seconds))
            await emit_simulation_event(
                db,
                event_type="ev.charging.progress",
                entity_type="bus",
                entity_id=bus.bus_code,
                severity="INFO",
                source_type="SIMULATED_EV",
                simulation_flag=True,
                scenario_id=scenario_id,
                payload={
                    "session_id": active_session.id,
                    "bus_code": bus.bus_code,
                    "zone_code": in_zone.zone_code,
                    "battery_pct": bat.battery_pct,
                    "energy_delivered_kwh": active_session.energy_delivered_kwh,
                },
                commit=False,
            )
    else:
        # Normal discharging while driving
        delta_pct = (consumed_kwh / bat.capacity_kwh) * 100.0
        bat.battery_pct = max(12.0, round(bat.battery_pct - delta_pct, 2))
        bat.charging_state = "DISCHARGING" if distance_moved_m > 0 else "IDLE"
        bat.active_zone_id = None

        if active_session:
            active_session.status = "COMPLETED"
            active_session.ended_at = now
            active_session.current_battery_pct = bat.battery_pct
            await emit_simulation_event(
                db,
                event_type="ev.charging.completed",
                entity_type="bus",
                entity_id=bus.bus_code,
                severity="INFO",
                source_type="SIMULATED_EV",
                simulation_flag=True,
                scenario_id=scenario_id or active_session.scenario_id,
                payload={
                    "session_id": active_session.id,
                    "bus_code": bus.bus_code,
                    "zone_code": active_session.zone_code,
                    "energy_delivered_kwh": active_session.energy_delivered_kwh,
                    "duration_seconds": active_session.duration_seconds,
                    "battery_pct": bat.battery_pct,
                },
                commit=False,
            )

    bat.estimated_range_km = round(
        (bat.battery_pct / 100.0) * (bat.capacity_kwh / CONSUMPTION_KWH_PER_KM), 1
    )
    bat.last_updated_at = now

    db.add(
        EnergyRecord(
            bus_id=bus.id,
            bus_code=bus.bus_code,
            distance_m=round(distance_moved_m, 1),
            energy_consumed_kwh=consumed_kwh,
            energy_charged_kwh=charged_kwh,
            battery_pct=bat.battery_pct,
        )
    )

    if bat.battery_pct <= 22.0:
        await emit_simulation_event(
            db,
            event_type="ev.charging.warning",
            entity_type="bus",
            entity_id=bus.bus_code,
            severity="MEDIUM",
            source_type="SIMULATED_EV",
            simulation_flag=True,
            scenario_id=scenario_id,
            payload={"bus_code": bus.bus_code, "battery_pct": bat.battery_pct},
            commit=False,
        )

    db.commit()
    db.refresh(bat)
    return bat
