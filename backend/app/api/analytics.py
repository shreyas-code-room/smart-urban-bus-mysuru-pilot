from datetime import datetime, timezone
from pathlib import Path
import json
from typing import Any

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.buses import serialize_live_bus
from app.core.config import ROOT_DIR, get_settings
from app.core.security import require_roles
from app.database.session import get_db
from app.models.domain import (
    AuditLog,
    Bus,
    BusStop,
    EtaPrediction,
    GpsLocation,
    Notification,
    RoadSegment,
    Route,
    TrafficEvent,
    User,
)

router = APIRouter(tags=["Analytics & Governance"])


def _compute_prediction_analytics(db: Session) -> dict[str, Any]:
    preds = db.scalars(
        select(EtaPrediction).order_by(EtaPrediction.generated_at.desc()).limit(200)
    ).all()

    # Check if an offline ML evaluation report exists from services/eta-engine/train_ml.py
    ml_report_path = ROOT_DIR / "data" / "processed" / "ml_evaluation_report.json"
    ml_report = None
    if ml_report_path.exists():
        try:
            ml_report = json.loads(ml_report_path.read_text(encoding="utf-8"))
        except Exception:
            ml_report = None

    recent_comparisons = []
    abs_diffs = []
    for p in preds[:30]:
        bus = db.get(Bus, p.bus_id)
        stop = db.get(BusStop, p.stop_id)
        route = db.get(Route, p.route_id) if p.route_id else None
        # Compare predicted vs reference arrival difference (schedule deviation) and observed if arrived
        diff_s = abs(p.delay_seconds)
        abs_diffs.append(diff_s)
        recent_comparisons.append(
            {
                "bus_code": bus.bus_code if bus else p.bus_id,
                "route_code": route.route_code if route else None,
                "stop_name": stop.stop_name if stop else p.stop_id,
                "predicted_arrival": p.predicted_arrival,
                "reference_arrival": p.reference_arrival,
                "delay_seconds": p.delay_seconds,
                "prediction_method": p.prediction_method,
                "model_version": p.model_version,
                "generated_at": p.generated_at,
                "quality_status": p.quality_status,
            }
        )

    mae_s = ml_report.get("best_mae_seconds") if ml_report else None
    medae_s = ml_report.get("best_medae_seconds") if ml_report else None
    rmse_s = ml_report.get("best_rmse_seconds") if ml_report else None

    return {
        "evaluation_status": (
            "OFFLINE_SYNTHETIC_BENCHMARK_VERIFIED"
            if ml_report
            else "BASELINE_LIVE_COLLECTION_IN_PROGRESS"
        ),
        "transparency_note": (
            "Baseline ETA uses real road distance, speed, dwell time, and traffic factors. "
            "ML regression benchmarks are evaluated on synthetic pilot trip logs when trained—never fabricated."
        ),
        "model_version": ml_report.get("best_model_name", "v1.0-mysuru-baseline") if ml_report else "v1.0-mysuru-baseline",
        "evaluation_period": ml_report.get("evaluation_period", "Pilot Active Window") if ml_report else "Pilot Active Window",
        "trips_evaluated": ml_report.get("trips_evaluated", 0) if ml_report else 0,
        "predictions_recorded": len(preds),
        "mae_seconds": mae_s,
        "medae_seconds": medae_s,
        "rmse_seconds": rmse_s,
        "ml_benchmarks": ml_report.get("models", []) if ml_report else [],
        "recent_predictions": recent_comparisons,
    }


@router.get("/api/analytics/predictions")
def public_prediction_analytics(db: Session = Depends(get_db)) -> dict[str, Any]:
    return _compute_prediction_analytics(db)


@router.get("/api/admin/analytics/predictions")
def admin_prediction_analytics(
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("admin", "operator")),
) -> dict[str, Any]:
    return _compute_prediction_analytics(db)


@router.get("/api/admin/analytics/overview")
def admin_analytics_overview(
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("admin", "operator")),
) -> dict[str, Any]:
    settings = get_settings()
    buses = db.scalars(select(Bus)).all()
    live_buses = [serialize_live_bus(db, b) for b in buses]

    total_buses = len(live_buses)
    active_buses = sum(1 for b in live_buses if b.operational_status == "ACTIVE" and not b.is_stale)
    delayed_buses = sum(1 for b in live_buses if b.delay_seconds >= settings.ETA_DELAY_THRESHOLD)
    stale_buses = sum(1 for b in live_buses if b.is_stale or b.operational_status == "STALE")
    avg_delay = round(sum(b.delay_seconds for b in live_buses) / max(1, total_buses), 1)
    avg_speed = round(sum(b.current_speed for b in live_buses) / max(1, total_buses), 1)

    routes_count = db.scalar(select(func.count(Route.id)).where(Route.is_active.is_(True))) or 0
    stops_count = db.scalar(select(func.count(BusStop.id)).where(BusStop.is_active.is_(True))) or 0
    active_incidents = db.scalar(select(func.count(TrafficEvent.id)).where(TrafficEvent.ended_at.is_(None))) or 0
    total_incidents = db.scalar(select(func.count(TrafficEvent.id))) or 0
    notifications_sent = db.scalar(select(func.count(Notification.id))) or 0
    gps_points_logged = db.scalar(select(func.count(GpsLocation.id))) or 0

    return {
        "total_buses": total_buses,
        "active_buses": active_buses,
        "delayed_buses": delayed_buses,
        "stale_buses": stale_buses,
        "configured_routes": routes_count,
        "configured_stops": stops_count,
        "active_traffic_incidents": active_incidents,
        "total_traffic_incidents": total_incidents,
        "notifications_sent": notifications_sent,
        "gps_points_logged": gps_points_logged,
        "average_delay_seconds": avg_delay,
        "average_speed_kmh": avg_speed,
        "fleet_utilization_pct": round((active_buses / max(1, total_buses)) * 100.0, 1),
        "generated_at": datetime.now(timezone.utc).isoformat(),
    }


@router.get("/api/admin/analytics/routes")
def admin_analytics_routes(
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("admin", "operator")),
) -> list[dict[str, Any]]:
    routes = db.scalars(select(Route).order_by(Route.route_code)).all()
    out = []
    for r in routes:
        live_buses = [serialize_live_bus(db, b) for b in r.buses]
        avg_speed = round(sum(b.current_speed for b in live_buses) / max(1, len(live_buses)), 1)
        avg_delay = round(sum(b.delay_seconds for b in live_buses) / max(1, len(live_buses)), 1)
        out.append(
            {
                "route_id": r.id,
                "route_code": r.route_code,
                "route_name": r.route_name,
                "total_distance_m": r.total_distance,
                "estimated_duration_s": r.estimated_duration,
                "assigned_bus_count": len(r.buses),
                "average_speed_kmh": avg_speed,
                "average_delay_seconds": avg_delay,
                "source_type": r.source_type,
                "verification_status": r.verification_status,
            }
        )
    return out


@router.get("/api/admin/analytics/delays")
def admin_analytics_delays(
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("admin", "operator")),
) -> list[dict[str, Any]]:
    events = db.scalars(select(TrafficEvent).order_by(TrafficEvent.started_at.desc()).limit(50)).all()
    return [
        {
            "event_id": ev.id,
            "event_type": ev.event_type,
            "severity": ev.severity,
            "segment_id": ev.affected_segment_id,
            "started_at": ev.started_at,
            "ended_at": ev.ended_at,
            "source_type": ev.source_type,
            "simulation_flag": ev.simulation_flag,
        }
        for ev in events
    ]


@router.get("/api/admin/audit-logs")
def list_audit_logs(
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("admin", "operator")),
) -> list[dict[str, Any]]:
    logs = db.scalars(select(AuditLog).order_by(AuditLog.timestamp.desc()).limit(100)).all()
    return [
        {
            "id": l.id,
            "user_id": l.user_id,
            "action": l.action,
            "entity_type": l.entity_type,
            "entity_id": l.entity_id,
            "timestamp": l.timestamp,
            "metadata": l.event_metadata,
        }
        for l in logs
    ]


@router.get("/api/admin/data-sources")
def get_data_sources_summary(
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("admin", "operator")),
) -> dict[str, Any]:
    settings = get_settings()
    routes_count = db.scalar(select(func.count(Route.id))) or 0
    stops_count = db.scalar(select(func.count(BusStop.id))) or 0
    segments_count = db.scalar(select(func.count(RoadSegment.id))) or 0
    buses_count = db.scalar(select(func.count(Bus.id))) or 0
    return {
        "provenance_policy": "All operational records carry explicit source_type and simulation_flag indicators.",
        "map_attribution": settings.MAP_ATTRIBUTION,
        "external_traffic": {
            "tomtom_configured": bool(settings.TOMTOM_API_KEY.strip()),
            "here_configured": bool(settings.HERE_API_KEY.strip()),
            "active_mode": "SIMULATED_TRAFFIC" if not (settings.TOMTOM_API_KEY or settings.HERE_API_KEY) else settings.TRAFFIC_PROVIDER,
        },
        "fcm_configured": bool(settings.FIREBASE_CREDENTIALS_PATH.strip()),
        "datasets": {
            "routes": routes_count,
            "stops": stops_count,
            "road_segments": segments_count,
            "buses": buses_count,
        },
    }
