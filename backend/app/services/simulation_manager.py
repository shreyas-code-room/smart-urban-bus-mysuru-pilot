"""
Integrated Route-Following GPS & Traffic Simulation Orchestrator.
Moves buses strictly along real Mysuru OSRM road polylines using geodesic distance interpolation,
handles stop dwell times, responds to intersecting road-segment traffic events, and drives the
5 repeatable Conference Demonstration Scenarios.
"""
from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Any, Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.database.session import SessionLocal
from app.models.domain import (
    Bus,
    GpsLocation,
    LiveBusStatus,
    RoadSegment,
    Route,
    RouteStop,
    TrafficEvent,
)
from app.services.adas_simulation import trigger_adas_event
from app.services.eta_service import compute_bus_etas
from app.services.ev_charging_simulation import update_bus_energy_and_charging
from app.services.geo import (
    geometries_intersect_or_near,
    interpolate_along_polyline,
    polyline_cumulative_distances,
)
from app.services.notification_service import dispatch_targeted_notifications, evaluate_delay_and_notify
from app.services.v2i_simulation import evaluate_bus_junction_proximity, request_and_evaluate_tsp
from app.websocket.manager import ws_manager

logger = logging.getLogger(__name__)


@dataclass
class VirtualBusState:
    bus_code: str
    distance_m: float = 0.0
    direction_sign: int = 1  # +1 forward, -1 reverse
    dwell_remaining_s: float = 0.0
    last_visited_stop_seq: Optional[int] = None


class SimulationManager:
    def __init__(self) -> None:
        self.status: str = "RUNNING"  # RUNNING | PAUSED | STOPPED
        self.speed_multiplier: float = get_settings().SIMULATION_SPEED
        self.active_scenario: Optional[str] = "SCENARIO_1_NORMAL"
        self.gps_disconnected_buses: set[str] = set()
        self.bus_states: dict[str, VirtualBusState] = {}
        self.updated_at: datetime = datetime.now(timezone.utc)
        self.last_tick_at: Optional[datetime] = None
        self.next_expected_tick_at: Optional[datetime] = None
        self.last_tick_bus_count: int = 0
        self._task: Optional[asyncio.Task[None]] = None
        self._stop_event = asyncio.Event()

    def start_background_loop(self) -> None:
        if self._task is None or self._task.done():
            self._stop_event.clear()
            self.next_expected_tick_at = datetime.now(timezone.utc) + timedelta(
                seconds=get_settings().GPS_UPDATE_INTERVAL
            )
            self._task = asyncio.create_task(self._run_loop())
            logger.info(
                "GPS/Traffic simulation background loop started (interval=%ss).",
                get_settings().GPS_UPDATE_INTERVAL,
            )

    async def stop_background_loop(self) -> None:
        self._stop_event.set()
        if self._task and not self._task.done():
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
            logger.info("GPS/Traffic simulation background loop stopped.")

    async def _run_loop(self) -> None:
        settings = get_settings()
        while not self._stop_event.is_set():
            try:
                if self.status == "RUNNING":
                    await self.step_once(dt_seconds=settings.GPS_UPDATE_INTERVAL)
            except Exception as exc:
                logger.exception("Simulation tick error: %s", exc)
            self.next_expected_tick_at = datetime.now(timezone.utc) + timedelta(
                seconds=settings.GPS_UPDATE_INTERVAL
            )
            try:
                await asyncio.wait_for(self._stop_event.wait(), timeout=settings.GPS_UPDATE_INTERVAL)
            except asyncio.TimeoutError:
                continue

    def _init_bus_state(self, bus: Bus, total_dist: float, index: int) -> VirtualBusState:
        # Stagger buses along route for natural initial spacing
        start_offsets = [0.08, 0.42, 0.18, 0.55, 0.25]
        frac = start_offsets[index % len(start_offsets)]
        st = VirtualBusState(bus_code=bus.bus_code, distance_m=round(total_dist * frac, 1))
        self.bus_states[bus.bus_code] = st
        return st

    def reset_positions(self, db: Session) -> None:
        self.bus_states.clear()
        self.gps_disconnected_buses.clear()
        buses = db.scalars(select(Bus).order_by(Bus.bus_code)).all()
        for idx, bus in enumerate(buses):
            if bus.assigned_route and bus.assigned_route.route_geojson:
                coords = bus.assigned_route.route_geojson.get("coordinates", [])
                cum = polyline_cumulative_distances(coords)
                total = cum[-1] if cum else bus.assigned_route.total_distance
                st = self._init_bus_state(bus, total, idx)
                lat, lon, hdg = interpolate_along_polyline(coords, st.distance_m)
                now = datetime.now(timezone.utc)
                live = bus.live_status
                if live is None:
                    live = LiveBusStatus(
                        bus_id=bus.id,
                        latitude=lat,
                        longitude=lon,
                        current_speed=26.0,
                        heading=hdg,
                        last_updated_at=now,
                        operational_status="ACTIVE",
                        traffic_status="NORMAL",
                        delay_seconds=0,
                        data_source="SIMULATED_GPS",
                        simulation_flag=True,
                    )
                    db.add(live)
                else:
                    live.latitude = lat
                    live.longitude = lon
                    live.current_speed = 26.0
                    live.heading = hdg
                    live.last_updated_at = now
                    live.operational_status = "ACTIVE"
                    live.traffic_status = "NORMAL"
                    live.delay_seconds = 0
                bus.operational_status = "ACTIVE"
                compute_bus_etas(db, bus, live, now=now, persist=False)
        db.commit()
        self.updated_at = datetime.now(timezone.utc)

    async def step_once(self, dt_seconds: float = 3.0) -> int:
        from app.api.buses import serialize_live_bus

        db: Session = SessionLocal()
        updated_count = 0
        try:
            buses = db.scalars(select(Bus).order_by(Bus.bus_code)).all()
            active_events = db.scalars(select(TrafficEvent).where(TrafficEvent.ended_at.is_(None))).all()
            segments_by_id = {s.id: s for s in db.scalars(select(RoadSegment)).all()}
            now = datetime.now(timezone.utc)
            sim_dt = dt_seconds * self.speed_multiplier

            for idx, bus in enumerate(buses):
                if bus.data_mode != "SIMULATED_GPS":
                    continue
                if bus.bus_code in self.gps_disconnected_buses:
                    # Simulate GPS disconnection: do not emit updates so freshness checker marks STALE
                    continue
                route: Optional[Route] = bus.assigned_route
                if not route or not route.route_geojson:
                    continue
                coords = route.route_geojson.get("coordinates", [])
                if len(coords) < 2:
                    continue

                cum = polyline_cumulative_distances(coords)
                total_dist = cum[-1]
                if total_dist <= 0:
                    continue

                st = self.bus_states.get(bus.bus_code)
                if st is None:
                    st = self._init_bus_state(bus, total_dist, idx)

                # Determine traffic impact along this bus's current route & position
                bus_severity = "NORMAL"
                severity_rank = {"NORMAL": 0, "RECOVERY": 0, "MODERATE": 1, "HEAVY": 2, "BLOCKED": 3}
                for ev in active_events:
                    seg_geojson = ev.affected_geojson
                    if not seg_geojson and ev.affected_segment_id and ev.affected_segment_id in segments_by_id:
                        seg_geojson = segments_by_id[ev.affected_segment_id].geometry_geojson
                    if seg_geojson and geometries_intersect_or_near(route.route_geojson, seg_geojson, threshold_m=150.0):
                        if severity_rank.get(ev.severity, 0) > severity_rank.get(bus_severity, 0):
                            bus_severity = ev.severity

                # Handle stop dwell time
                if st.dwell_remaining_s > 0:
                    st.dwell_remaining_s = max(0.0, st.dwell_remaining_s - sim_dt)
                    speed_kmh = 0.0
                elif bus_severity == "BLOCKED":
                    # Road blockage prevents bus from advancing past the blocked zone
                    speed_kmh = 0.0
                else:
                    base_speed = 26.0
                    if bus_severity == "MODERATE":
                        speed_kmh = 15.0
                    elif bus_severity == "HEAVY":
                        speed_kmh = 8.0
                    else:
                        speed_kmh = base_speed

                    step_dist = (speed_kmh / 3.6) * sim_dt * st.direction_sign
                    next_dist = st.distance_m + step_dist

                    # Reverse cleanly at route endpoints
                    if next_dist >= total_dist:
                        next_dist = total_dist
                        st.direction_sign = -1
                        st.last_visited_stop_seq = None
                    elif next_dist <= 0.0:
                        next_dist = 0.0
                        st.direction_sign = 1
                        st.last_visited_stop_seq = None

                    # Check if bus crossed a stop for realistic dwell time
                    route_stops = sorted(route.route_stops, key=lambda x: x.stop_sequence)
                    for rs in route_stops:
                        if st.last_visited_stop_seq == rs.stop_sequence:
                            continue
                        crossed_forward = st.direction_sign > 0 and st.distance_m < rs.distance_from_start_m <= next_dist
                        crossed_reverse = st.direction_sign < 0 and next_dist <= rs.distance_from_start_m < st.distance_m
                        if crossed_forward or crossed_reverse:
                            next_dist = rs.distance_from_start_m
                            st.dwell_remaining_s = float(min(rs.dwell_time_seconds, 12))
                            st.last_visited_stop_seq = rs.stop_sequence
                            speed_kmh = 0.0
                            break

                    st.distance_m = next_dist

                lat, lon, hdg = interpolate_along_polyline(coords, st.distance_m)
                if st.direction_sign < 0:
                    hdg = (hdg + 180.0) % 360.0

                db.add(
                    GpsLocation(
                        bus_id=bus.id,
                        route_id=route.id,
                        latitude=lat,
                        longitude=lon,
                        speed_kmh=speed_kmh,
                        heading=hdg,
                        recorded_at=now,
                        received_at=now,
                        source_type="SIMULATED_GPS",
                        simulation_flag=True,
                    )
                )

                live = bus.live_status
                if live is None:
                    live = LiveBusStatus(
                        bus_id=bus.id,
                        latitude=lat,
                        longitude=lon,
                        current_speed=speed_kmh,
                        heading=hdg,
                        last_updated_at=now,
                        operational_status="ACTIVE",
                        traffic_status=bus_severity,
                        data_source="SIMULATED_GPS",
                        simulation_flag=True,
                    )
                    db.add(live)
                else:
                    live.latitude = lat
                    live.longitude = lon
                    live.current_speed = speed_kmh
                    live.heading = hdg
                    live.last_updated_at = now
                    live.operational_status = "BLOCKED" if bus_severity == "BLOCKED" else "ACTIVE"
                    live.traffic_status = bus_severity
                    live.data_source = "SIMULATED_GPS"
                    live.simulation_flag = True

                bus.operational_status = live.operational_status
                db.flush()

                eta_summary = compute_bus_etas(db, bus, live, now=now, persist=True)
                created_notifs = evaluate_delay_and_notify(
                    db, bus=bus, route=route, eta_summary=eta_summary, is_simulation=True
                )
                db.commit()
                db.refresh(bus)
                updated_count += 1

                # Update simulated EV battery/charging and V2I junction proximity
                moved_m = (speed_kmh / 3.6) * sim_dt if speed_kmh > 0 else 0.0
                await update_bus_energy_and_charging(
                    db,
                    bus=bus,
                    lat=lat,
                    lon=lon,
                    distance_moved_m=moved_m,
                    dt_seconds=sim_dt,
                    scenario_id=self.active_scenario,
                )
                await evaluate_bus_junction_proximity(db, bus, lat, lon)

                serialized = serialize_live_bus(db, bus).model_dump(mode="json")
                await ws_manager.broadcast_event(
                    event_type="bus.location.updated",
                    entity_type="bus",
                    entity_id=bus.bus_code,
                    payload=serialized,
                    source_type="SIMULATED_GPS",
                    simulation_flag=True,
                )
                await ws_manager.broadcast_event(
                    event_type="bus.eta.updated",
                    entity_type="bus",
                    entity_id=bus.bus_code,
                    payload={
                        "bus_code": bus.bus_code,
                        "route_code": route.route_code,
                        "next_stop_name": eta_summary.get("next_stop_name"),
                        "next_eta_seconds": eta_summary.get("next_eta_seconds"),
                        "delay_seconds": eta_summary.get("max_delay_seconds", 0),
                        "traffic_status": eta_summary.get("traffic_status", "NORMAL"),
                    },
                    source_type="SIMULATED_GPS",
                    simulation_flag=True,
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
                            "is_simulation": True,
                        },
                        source_type="SIMULATED_TRAFFIC",
                        simulation_flag=True,
                    )
        finally:
            db.close()
        if updated_count > 0:
            tick_done = datetime.now(timezone.utc)
            self.last_tick_at = tick_done
            self.last_tick_bus_count = updated_count
            self.next_expected_tick_at = tick_done + timedelta(
                seconds=get_settings().GPS_UPDATE_INTERVAL
            )
            self.updated_at = tick_done
        return updated_count

    async def trigger_conference_scenario(
        self,
        db: Session,
        scenario_id: str,
        bus_code: str = "MY-102",
        segment_id: Optional[str] = None,
    ) -> dict[str, Any]:
        now = datetime.now(timezone.utc)
        self.active_scenario = scenario_id
        self.updated_at = now

        bus = db.scalars(select(Bus).where(Bus.bus_code == bus_code)).first()
        if not bus:
            bus = db.scalars(select(Bus).order_by(Bus.bus_code)).first()

        # Pick a mid-corridor segment matching the target bus's route (avoid shared hub SEG-1)
        seg = db.get(RoadSegment, segment_id) if segment_id else None
        if seg is None and bus and bus.assigned_route:
            route_segs = db.scalars(
                select(RoadSegment)
                .where(RoadSegment.id.like(f"{bus.assigned_route.route_code}-SEG-%"))
                .order_by(RoadSegment.id)
            ).all()
            if route_segs:
                seg = route_segs[min(2, len(route_segs) - 1)]
        if seg is None:
            seg = db.scalars(select(RoadSegment)).first()

        if scenario_id == "SCENARIO_1_NORMAL":
            # Resolve any active traffic events and reconnect all GPS
            active = db.scalars(select(TrafficEvent).where(TrafficEvent.ended_at.is_(None))).all()
            for ev in active:
                ev.ended_at = now
                ev.severity = "RECOVERY"
            self.gps_disconnected_buses.clear()
            self.status = "RUNNING"
            self.reset_positions(db)
            await ws_manager.broadcast_event(
                "simulation.started", "simulation", "conference", {"scenario": scenario_id}, "SIMULATED_GPS", True
            )
            return {"scenario": scenario_id, "message": "Normal multi-bus movement active across Mysuru demo routes."}

        if scenario_id in ("SCENARIO_2_CONGESTION", "SCENARIO_3_BLOCKAGE"):
            severity = "HEAVY" if scenario_id == "SCENARIO_2_CONGESTION" else "BLOCKED"
            ev_type = "TRAFFIC_CONGESTION" if severity == "HEAVY" else "ROAD_BLOCKAGE"
            ev = TrafficEvent(
                event_type=ev_type,
                severity=severity,
                affected_segment_id=seg.id if seg else None,
                affected_geojson=seg.geometry_geojson if seg else None,
                source_type="SIMULATED_TRAFFIC",
                simulation_flag=True,
                notes=(
                    f"Conference demo {severity} event on {seg.road_name if seg else 'corridor'}."
                ),
            )
            db.add(ev)
            db.flush()
            notifs_sent = 0
            if bus:
                eta_summary = compute_bus_etas(db, bus, bus.live_status, now=now, persist=True)
                created = evaluate_delay_and_notify(
                    db, bus=bus, route=bus.assigned_route, eta_summary=eta_summary, is_simulation=True
                )
                notifs_sent = len(created)
            db.commit()
            await ws_manager.broadcast_event(
                "traffic.event.created",
                "traffic_event",
                ev.id,
                {
                    "id": ev.id,
                    "event_type": ev.event_type,
                    "severity": ev.severity,
                    "affected_segment_id": ev.affected_segment_id,
                    "road_name": seg.road_name if seg else None,
                    "affected_geojson": ev.affected_geojson,
                    "simulation_flag": True,
                },
                "SIMULATED_TRAFFIC",
                True,
            )
            await self.step_once(dt_seconds=1.0)
            return {
                "scenario": scenario_id,
                "traffic_event_id": ev.id,
                "severity": severity,
                "segment_id": seg.id if seg else None,
                "notifications_created": notifs_sent,
            }

        if scenario_id == "SCENARIO_4_RECOVERY":
            active = db.scalars(select(TrafficEvent).where(TrafficEvent.ended_at.is_(None))).all()
            for ev in active:
                ev.ended_at = now
                ev.severity = "RECOVERY"
            self.gps_disconnected_buses.clear()
            notifs_sent = 0
            if bus:
                eta_summary = compute_bus_etas(db, bus, bus.live_status, now=now, persist=True)
                pred_min = max(1, round((eta_summary.get("next_eta_seconds") or 360) / 60))
                created = dispatch_targeted_notifications(
                    db,
                    bus=bus,
                    route=bus.assigned_route,
                    stop_id=eta_summary.get("next_stop_id"),
                    event_id=f"recovery:demo:{now.strftime('%Y%m%d%H%M')}:{bus.bus_code}",
                    notification_type="TRAFFIC_RECOVERY",
                    title=f"[DEMO SIMULATION] Traffic Cleared – {bus.bus_code}",
                    message=(
                        f"[DEMO SIMULATION] Traffic has cleared along your bus route ({bus.bus_code}). "
                        f"Your updated arrival time is {pred_min} minutes."
                    ),
                    is_simulation=True,
                )
                notifs_sent = len(created)
            db.commit()
            for ev in active:
                await ws_manager.broadcast_event(
                    "traffic.event.resolved",
                    "traffic_event",
                    ev.id,
                    {"id": ev.id, "severity": "RECOVERY", "affected_segment_id": ev.affected_segment_id},
                    "SIMULATED_TRAFFIC",
                    True,
                )
            await self.step_once(dt_seconds=1.0)
            return {
                "scenario": scenario_id,
                "resolved_events": len(active),
                "notifications_created": notifs_sent,
            }

        if scenario_id == "SCENARIO_5_GPS_STALE":
            target_code = bus.bus_code if bus else bus_code
            self.gps_disconnected_buses.add(target_code)
            if bus and bus.live_status:
                # Backdate last_updated_at beyond GPS_STALE_THRESHOLD_SECONDS so stale state shows immediately
                from datetime import timedelta

                bus.live_status.last_updated_at = now - timedelta(seconds=get_settings().GPS_STALE_THRESHOLD_SECONDS + 15)
                bus.live_status.operational_status = "STALE"
                bus.operational_status = "STALE"
                db.commit()
                await ws_manager.broadcast_event(
                    "bus.status.changed",
                    "bus",
                    target_code,
                    {"bus_code": target_code, "operational_status": "STALE", "is_stale": True},
                    "SIMULATED_GPS",
                    True,
                )
            return {
                "scenario": scenario_id,
                "disconnected_bus": target_code,
                "message": f"GPS feed paused for {target_code}; marked STALE with last known coordinates.",
            }

        if scenario_id == "SCENARIO_6_ADAS_SAFETY":
            target_bus = bus or db.scalars(select(Bus).order_by(Bus.bus_code)).first()
            if not target_bus:
                return {"scenario": scenario_id, "error": "No bus found"}
            adas_ev = await trigger_adas_event(
                db,
                bus=target_bus,
                event_type="PEDESTRIAN_DETECTED",
                scenario_id=scenario_id,
            )
            return {
                "scenario": scenario_id,
                "adas_event_id": adas_ev.id,
                "bus_code": target_bus.bus_code,
                "severity": adas_ev.severity,
            }

        if scenario_id == "SCENARIO_7_V2I_PRIORITY":
            from app.models.subsystems import Junction

            target_bus = bus or db.scalars(select(Bus).order_by(Bus.bus_code)).first()
            j = db.scalars(select(Junction).order_by(Junction.junction_code)).first()
            if not target_bus or not j:
                return {"scenario": scenario_id, "error": "Bus or Junction not configured"}
            res = await request_and_evaluate_tsp(
                db, bus=target_bus, junction=j, auto_decide=True, scenario_id=scenario_id
            )
            return {
                "scenario": scenario_id,
                "bus_code": target_bus.bus_code,
                "junction_code": j.junction_code,
                "status": res["request"].status,
                "signal_phase": res["signal"].current_phase,
            }

        if scenario_id == "SCENARIO_8_EV_CHARGING":
            from app.models.subsystems import ChargingZone

            target_bus = bus or db.scalars(select(Bus).order_by(Bus.bus_code)).first()
            zone = db.scalars(select(ChargingZone).order_by(ChargingZone.zone_code)).first()
            if not target_bus or not zone:
                return {"scenario": scenario_id, "error": "Bus or ChargingZone not configured"}
            bat = await update_bus_energy_and_charging(
                db,
                bus=target_bus,
                lat=zone.latitude,
                lon=zone.longitude,
                distance_moved_m=0.0,
                dt_seconds=90.0,
                scenario_id=scenario_id,
            )
            return {
                "scenario": scenario_id,
                "bus_code": target_bus.bus_code,
                "zone_code": zone.zone_code,
                "battery_pct": bat.battery_pct,
                "charging_state": bat.charging_state,
            }

        if scenario_id == "SCENARIO_9_INTEGRATED_SMART_CORRIDOR":
            from app.models.subsystems import ChargingZone, Junction

            # 1. Reset to clean running state
            for ev_old in db.scalars(select(TrafficEvent).where(TrafficEvent.ended_at.is_(None))).all():
                ev_old.ended_at = now
                ev_old.severity = "RECOVERY"
            self.gps_disconnected_buses.clear()
            self.status = "RUNNING"
            self.reset_positions(db)

            # 2. Introduce congestion on MY-R02
            ev_cong = TrafficEvent(
                event_type="TRAFFIC_CONGESTION",
                severity="HEAVY",
                affected_segment_id=seg.id if seg else None,
                affected_geojson=seg.geometry_geojson if seg else None,
                source_type="SIMULATED_TRAFFIC",
                simulation_flag=True,
                notes="Integrated Smart Corridor Demo: Heavy congestion on MY-R02.",
            )
            db.add(ev_cong)
            db.flush()

            b101 = db.scalars(select(Bus).where(Bus.bus_code == "MY-101")).first() or bus
            b102 = db.scalars(select(Bus).where(Bus.bus_code == "MY-102")).first() or bus
            b103 = db.scalars(select(Bus).where(Bus.bus_code == "MY-103")).first() or bus

            # 3. Trigger ADAS safety event on MY-101
            adas_ev = None
            if b101:
                adas_ev = await trigger_adas_event(
                    db, bus=b101, event_type="PEDESTRIAN_DETECTED", scenario_id=scenario_id
                )

            # 4. Trigger V2I priority request for MY-102
            v2i_res = None
            j = db.scalars(select(Junction).order_by(Junction.junction_code)).first()
            if b102 and j:
                v2i_res = await request_and_evaluate_tsp(
                    db, bus=b102, junction=j, auto_decide=True, force_decision="APPROVED", scenario_id=scenario_id
                )

            # 5. Move MY-103 into charging zone
            bat_res = None
            zone = db.scalars(select(ChargingZone).order_by(ChargingZone.zone_code)).first()
            if b103 and zone:
                bat_res = await update_bus_energy_and_charging(
                    db,
                    bus=b103,
                    lat=zone.latitude,
                    lon=zone.longitude,
                    distance_moved_m=0.0,
                    dt_seconds=90.0,
                    scenario_id=scenario_id,
                )

            # 6. Update ETA and passenger notification for MY-102
            notifs_sent = 0
            if b102:
                eta_summary = compute_bus_etas(db, b102, b102.live_status, now=now, persist=True)
                created = evaluate_delay_and_notify(
                    db, bus=b102, route=b102.assigned_route, eta_summary=eta_summary, is_simulation=True
                )
                notifs_sent = len(created)
            db.commit()
            await self.step_once(dt_seconds=1.0)
            return {
                "scenario": scenario_id,
                "traffic_event_id": ev_cong.id,
                "adas_event_id": adas_ev.id if adas_ev else None,
                "v2i_status": v2i_res["request"].status if v2i_res else None,
                "ev_battery_pct": bat_res.battery_pct if bat_res else None,
                "notifications_created": notifs_sent,
            }

        return {"scenario": scenario_id}

    def get_state(self) -> dict[str, Any]:
        settings = get_settings()
        return {
            "status": self.status,
            "speed_multiplier": self.speed_multiplier,
            "active_scenario": self.active_scenario,
            "gps_disconnected_buses": sorted(self.gps_disconnected_buses),
            "updated_at": self.updated_at,
            "gps_update_interval_seconds": settings.GPS_UPDATE_INTERVAL,
            "gps_stale_threshold_seconds": settings.GPS_STALE_THRESHOLD_SECONDS,
            "last_update_at": self.last_tick_at,
            "next_expected_update_at": self.next_expected_tick_at,
            "active_simulated_buses": self.last_tick_bus_count or max(0, 5 - len(self.gps_disconnected_buses)),
            "traffic_provider": settings.TRAFFIC_PROVIDER,
            "data_source_label": "SIMULATED_GPS (Demo Only)",
        }


sim_manager = SimulationManager()
