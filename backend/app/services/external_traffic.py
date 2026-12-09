"""
Live External Traffic Integration Service (TomTom & HERE).
Fetches real Mysuru traffic flow & incidents server-side (never exposing API keys to clients)
and maps them to TrafficEvent records with `source_type="EXTERNAL_TRAFFIC_API"`, `simulation_flag=False`.
Falls back transparently when API keys are not configured.
"""
from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any

import httpx

try:
    import truststore
    truststore.inject_into_ssl()
except ImportError:
    pass
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.domain import RoadSegment, TrafficEvent

logger = logging.getLogger(__name__)

# Mysuru pilot corridor midpoints (City Bus Stand->Hebbal, ->Vijayanagar, ->Infosys)
MYSURU_BBOX = (12.275, 76.585, 12.380, 76.685)  # south, west, north, east
CORRIDOR_PROBES = [
    ("MY-R01-SEG-2", 12.3267, 76.6545, "Bannimantap / KRS Rd Corridor"),
    ("MY-R02-SEG-3", 12.3168, 76.6295, "Hunsur Road / Paduvarahalli Corridor"),
    ("MY-R03-SEG-3", 12.3418, 76.6275, "KRS Road / Metagalli Corridor"),
]


def _classify_tomtom_speed(current_kmh: float, free_flow_kmh: float, road_closure: bool) -> str:
    if road_closure or current_kmh <= 2.0:
        return "BLOCKED"
    ratio = current_kmh / max(free_flow_kmh, 1.0)
    if ratio < 0.45:
        return "HEAVY"
    if ratio < 0.72:
        return "MODERATE"
    return "NORMAL"


def _classify_here_jam(jam_factor: float, road_closed: bool = False) -> str:
    if road_closed or jam_factor >= 9.5:
        return "BLOCKED"
    if jam_factor >= 6.5:
        return "HEAVY"
    if jam_factor >= 3.5:
        return "MODERATE"
    return "NORMAL"


def sync_external_traffic(db: Session) -> dict[str, Any]:
    settings = get_settings()
    tomtom_key = settings.TOMTOM_API_KEY.strip()
    here_key = settings.HERE_API_KEY.strip()
    pref = settings.TRAFFIC_PROVIDER.lower().strip()

    provider_to_use = None
    if pref == "tomtom" and tomtom_key:
        provider_to_use = "tomtom"
    elif pref == "here" and here_key:
        provider_to_use = "here"
    elif tomtom_key:
        provider_to_use = "tomtom"
    elif here_key:
        provider_to_use = "here"

    if not provider_to_use:
        return {
            "synced": False,
            "provider": "simulation_fallback",
            "reason": "No TOMTOM_API_KEY or HERE_API_KEY configured in .env. Using local simulation.",
            "events_created": 0,
            "flow_samples": [],
        }

    now = datetime.now(timezone.utc)
    # Close previous EXTERNAL_TRAFFIC_API events before inserting fresh snapshot
    prev_external = db.scalars(
        select(TrafficEvent).where(
            TrafficEvent.source_type == "EXTERNAL_TRAFFIC_API",
            TrafficEvent.ended_at.is_(None),
        )
    ).all()
    for pev in prev_external:
        pev.ended_at = now

    flow_samples: list[dict[str, Any]] = []
    events_created = 0

    with httpx.Client(timeout=12.0) as client:
        if provider_to_use == "tomtom":
            for seg_id, lat, lon, label in CORRIDOR_PROBES:
                resp = client.get(
                    "https://api.tomtom.com/traffic/services/4/flowSegmentData/absolute/10/json",
                    params={"key": tomtom_key, "point": f"{lat},{lon}"},
                )
                resp.raise_for_status()
                fsd = resp.json().get("flowSegmentData", {})
                cur_spd = float(fsd.get("currentSpeed", 25.0))
                free_spd = float(fsd.get("freeFlowSpeed", 30.0))
                closure = bool(fsd.get("roadClosure", False))
                severity = _classify_tomtom_speed(cur_spd, free_spd, closure)

                flow_samples.append(
                    {
                        "segment_id": seg_id,
                        "label": label,
                        "current_speed_kmh": cur_spd,
                        "free_flow_speed_kmh": free_spd,
                        "severity": severity,
                        "provider": "tomtom",
                    }
                )

                if severity in ("MODERATE", "HEAVY", "BLOCKED"):
                    seg = db.get(RoadSegment, seg_id)
                    db.add(
                        TrafficEvent(
                            event_type="ROAD_CLOSURE" if severity == "BLOCKED" else "LIVE_TRAFFIC_CONGESTION",
                            severity=severity,
                            affected_segment_id=seg.id if seg else None,
                            affected_geojson=seg.geometry_geojson if seg else None,
                            source_type="EXTERNAL_TRAFFIC_API",
                            simulation_flag=False,
                            notes=f"TomTom Live Flow: {cur_spd:.1f} km/h vs {free_spd:.1f} km/h free-flow ({label})",
                        )
                    )
                    events_created += 1

        elif provider_to_use == "here":
            s, w, n, e = MYSURU_BBOX
            resp = client.get(
                "https://data.traffic.hereapi.com/v7/flow",
                params={
                    "apiKey": here_key,
                    "in": f"bbox:{w},{s},{e},{n}",
                    "locationReferencing": "shape",
                },
            )
            resp.raise_for_status()
            results = resp.json().get("results", [])
            for item in results[:25]:
                cf = item.get("currentFlow", {})
                jam = float(cf.get("jamFactor", 0.0))
                cur_spd = float(cf.get("speed", 25.0)) * 3.6
                free_spd = float(cf.get("freeFlow", 30.0)) * 3.6
                severity = _classify_here_jam(jam)
                desc = item.get("location", {}).get("description", "Mysuru Road")

                # Extract GeoJSON LineString if shape links are returned
                links = item.get("location", {}).get("shape", {}).get("links", [])
                coords: list[list[float]] = []
                for lk in links:
                    for pt in lk.get("points", []):
                        coords.append([pt["lng"], pt["lat"]])

                flow_samples.append(
                    {
                        "label": desc,
                        "current_speed_kmh": round(cur_spd, 1),
                        "free_flow_speed_kmh": round(free_spd, 1),
                        "jam_factor": jam,
                        "severity": severity,
                        "provider": "here",
                    }
                )

                if severity in ("MODERATE", "HEAVY", "BLOCKED") and len(coords) >= 2:
                    db.add(
                        TrafficEvent(
                            event_type="LIVE_TRAFFIC_CONGESTION",
                            severity=severity,
                            affected_geojson={"type": "LineString", "coordinates": coords},
                            source_type="EXTERNAL_TRAFFIC_API",
                            simulation_flag=False,
                            notes=f"HERE Live Flow ({desc}): {cur_spd:.1f} km/h, jamFactor={jam:.1f}",
                        )
                    )
                    events_created += 1

    db.commit()
    return {
        "synced": True,
        "provider": provider_to_use,
        "events_created": events_created,
        "flow_samples": flow_samples,
        "synced_at": now.isoformat(),
    }
