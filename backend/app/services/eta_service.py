"""
ETA Prediction Engine:
- Baseline ETA using remaining route distance, safe effective speed, and stop dwell times.
- Traffic-adjusted ETA using active intersecting traffic events (NORMAL, MODERATE, HEAVY, BLOCKED).
- Persists eta_predictions and computes transparent MAE / MedAE / RMSE metrics.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any, Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.domain import (
    Bus,
    EtaPrediction,
    LiveBusStatus,
    RoadSegment,
    Route,
    RouteStop,
    TrafficEvent,
)
from app.services.geo import geometries_intersect_or_near, project_point_onto_polyline

BASELINE_URBAN_SPEED_KMH = 24.0
MIN_SAFE_SPEED_KMH = 6.0

SEVERITY_SPEED_FACTOR = {
    "NORMAL": 1.0,
    "RECOVERY": 1.0,
    "MODERATE": 0.65,
    "HEAVY": 0.35,
    "BLOCKED": 0.08,
}


def compute_bus_etas(
    db: Session,
    bus: Bus,
    live: Optional[LiveBusStatus],
    now: Optional[datetime] = None,
    persist: bool = True,
) -> dict[str, Any]:
    now = now or datetime.now(timezone.utc)
    if bus.assigned_route_id is None:
        return {
            "bus_id": bus.id,
            "bus_code": bus.bus_code,
            "route_id": None,
            "route_code": None,
            "current_speed_kmh": live.current_speed if live else 0.0,
            "traffic_status": live.traffic_status if live else "NORMAL",
            "simulation_flag": live.simulation_flag if live else True,
            "next_stop_id": None,
            "next_stop_name": None,
            "distance_to_next_stop_m": 0.0,
            "remaining_route_distance_m": 0.0,
            "next_eta_seconds": None,
            "next_reference_eta_seconds": None,
            "max_delay_seconds": 0,
            "stops": [],
        }

    route: Optional[Route] = db.get(Route, bus.assigned_route_id)
    if route is None:
        return {
            "bus_id": bus.id,
            "bus_code": bus.bus_code,
            "route_id": None,
            "route_code": None,
            "current_speed_kmh": 0.0,
            "traffic_status": "NORMAL",
            "simulation_flag": True,
            "next_stop_id": None,
            "next_stop_name": None,
            "distance_to_next_stop_m": 0.0,
            "remaining_route_distance_m": 0.0,
            "next_eta_seconds": None,
            "next_reference_eta_seconds": None,
            "max_delay_seconds": 0,
            "stops": [],
        }

    route_stops = db.scalars(
        select(RouteStop).where(RouteStop.route_id == route.id).order_by(RouteStop.stop_sequence)
    ).all()

    coords = route.route_geojson.get("coordinates", []) if route.route_geojson else []
    if live and coords:
        along_m, _ = project_point_onto_polyline(live.latitude, live.longitude, coords)
    else:
        along_m = 0.0

    # Active traffic events affecting this route
    active_events = db.scalars(select(TrafficEvent).where(TrafficEvent.ended_at.is_(None))).all()
    worst_severity = "NORMAL"
    severity_rank = {"NORMAL": 0, "RECOVERY": 0, "MODERATE": 1, "HEAVY": 2, "BLOCKED": 3}

    for ev in active_events:
        seg_geojson = ev.affected_geojson
        if not seg_geojson and ev.affected_segment_id:
            seg = db.get(RoadSegment, ev.affected_segment_id)
            if seg:
                seg_geojson = seg.geometry_geojson
        if seg_geojson and geometries_intersect_or_near(route.route_geojson, seg_geojson, threshold_m=150.0):
            if severity_rank.get(ev.severity, 0) > severity_rank.get(worst_severity, 0):
                worst_severity = ev.severity

    # Determine safe speeds
    raw_speed = live.current_speed if live else BASELINE_URBAN_SPEED_KMH
    # Blend current speed with baseline urban speed when bus is momentarily stopped at a signal/stop
    baseline_speed_kmh = BASELINE_URBAN_SPEED_KMH
    if raw_speed >= MIN_SAFE_SPEED_KMH and worst_severity == "NORMAL":
        baseline_effective_kmh = 0.4 * raw_speed + 0.6 * BASELINE_URBAN_SPEED_KMH
    else:
        baseline_effective_kmh = baseline_speed_kmh

    factor = SEVERITY_SPEED_FACTOR.get(worst_severity, 1.0)
    if worst_severity == "NORMAL":
        traffic_effective_kmh = baseline_effective_kmh
    else:
        # When congested or blocked, reflect both active speed drop and corridor severity factor
        severity_capped_kmh = max(2.0 if worst_severity == "BLOCKED" else 5.5, BASELINE_URBAN_SPEED_KMH * factor)
        if live and live.current_speed > 0.5:
            traffic_effective_kmh = min(severity_capped_kmh, max(2.0, live.current_speed))
        else:
            traffic_effective_kmh = severity_capped_kmh

    baseline_mps = max(baseline_effective_kmh / 3.6, MIN_SAFE_SPEED_KMH / 3.6)
    traffic_mps = max(traffic_effective_kmh / 3.6, 0.6 if worst_severity == "BLOCKED" else MIN_SAFE_SPEED_KMH / 3.6)

    stops_out: list[dict[str, Any]] = []
    cumulative_dwell_s = 0
    next_stop_info: Optional[dict[str, Any]] = None
    max_delay_s = 0

    for rs in route_stops:
        if rs.distance_from_start_m + 35.0 < along_m:
            continue
        dist_rem = max(0.0, rs.distance_from_start_m - along_m)
        ref_eta_s = int(round(dist_rem / baseline_mps + cumulative_dwell_s))
        pred_eta_s = int(round(dist_rem / traffic_mps + cumulative_dwell_s))
        if worst_severity == "BLOCKED":
            # Add explicit blockage clearance penalty
            pred_eta_s = max(pred_eta_s, ref_eta_s + 900)
        delay_s = max(0, pred_eta_s - ref_eta_s)
        max_delay_s = max(max_delay_s, delay_s)

        pred_dt = now + timedelta(seconds=pred_eta_s)
        ref_dt = now + timedelta(seconds=ref_eta_s)

        item = {
            "stop_id": rs.stop_id,
            "stop_code": rs.stop.stop_code,
            "stop_name": rs.stop.stop_name,
            "stop_sequence": rs.stop_sequence,
            "distance_remaining_m": round(dist_rem, 1),
            "predicted_arrival": pred_dt,
            "reference_arrival": ref_dt,
            "eta_seconds": pred_eta_s,
            "reference_eta_seconds": ref_eta_s,
            "delay_seconds": delay_s,
            "traffic_status": worst_severity,
            "prediction_method": "TRAFFIC_ADJUSTED_BASELINE" if worst_severity != "NORMAL" else "BASELINE_DISTANCE_SPEED",
            "model_version": "v1.0-mysuru-baseline",
            "generated_at": now,
        }
        stops_out.append(item)
        if next_stop_info is None:
            next_stop_info = item

        if persist:
            db.add(
                EtaPrediction(
                    bus_id=bus.id,
                    route_id=route.id,
                    stop_id=rs.stop_id,
                    predicted_arrival=pred_dt,
                    reference_arrival=ref_dt,
                    delay_seconds=delay_s,
                    prediction_method=item["prediction_method"],
                    model_version=item["model_version"],
                    generated_at=now,
                    quality_status="SIMULATED" if (live.simulation_flag if live else True) else "LIVE",
                )
            )
        cumulative_dwell_s += rs.dwell_time_seconds

    remaining_route_m = max(0.0, route.total_distance - along_m)
    if live:
        live.traffic_status = worst_severity
        live.delay_seconds = next_stop_info["delay_seconds"] if next_stop_info else max_delay_s
        live.remaining_route_distance_m = round(remaining_route_m, 1)
        if next_stop_info:
            live.next_stop_id = next_stop_info["stop_id"]
            live.distance_to_next_stop_m = next_stop_info["distance_remaining_m"]

    return {
        "bus_id": bus.id,
        "bus_code": bus.bus_code,
        "route_id": route.id,
        "route_code": route.route_code,
        "current_speed_kmh": live.current_speed if live else 0.0,
        "traffic_status": worst_severity,
        "simulation_flag": live.simulation_flag if live else True,
        "next_stop_id": next_stop_info["stop_id"] if next_stop_info else None,
        "next_stop_name": next_stop_info["stop_name"] if next_stop_info else None,
        "distance_to_next_stop_m": next_stop_info["distance_remaining_m"] if next_stop_info else 0.0,
        "remaining_route_distance_m": round(remaining_route_m, 1),
        "next_eta_seconds": next_stop_info["eta_seconds"] if next_stop_info else None,
        "next_reference_eta_seconds": next_stop_info["reference_eta_seconds"] if next_stop_info else None,
        "max_delay_seconds": max_delay_s,
        "stops": stops_out,
    }
