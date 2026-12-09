"""
Traffic Simulation CLI (`services/traffic-simulator/traffic_simulator.py`).
Supports applying NORMAL, MODERATE, HEAVY, BLOCKED, and RECOVERY traffic states
against the central FastAPI backend, plus optional SUMO/TraCI integration hook.
"""
from __future__ import annotations

import argparse
import os
import httpx


def trigger_traffic_event(
    api_base: str,
    token: str,
    segment_id: str,
    severity: str,
    notes: str = "",
) -> dict:
    event_type = {
        "NORMAL": "TRAFFIC_NORMAL",
        "MODERATE": "MODERATE_CONGESTION",
        "HEAVY": "HEAVY_CONGESTION",
        "BLOCKED": "ROAD_BLOCKAGE",
        "RECOVERY": "TRAFFIC_RECOVERY",
    }[severity]

    resp = httpx.post(
        f"{api_base.rstrip('/')}/api/admin/traffic-events",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "event_type": event_type,
            "severity": severity,
            "affected_segment_id": segment_id,
            "source_type": "SIMULATED_TRAFFIC",
            "simulation_flag": True,
            "notes": notes or f"Simulated {severity} condition on {segment_id}",
        },
        timeout=15.0,
    )
    resp.raise_for_status()
    return resp.json()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Mysuru Traffic Simulator CLI")
    parser.add_argument("--segment-id", required=True)
    parser.add_argument("--severity", required=True, choices=["NORMAL", "MODERATE", "HEAVY", "BLOCKED", "RECOVERY"])
    parser.add_argument("--notes", default="")
    parser.add_argument("--email", default="operator@mysurusmartbus.in")
    parser.add_argument("--password", default="Operator@123")
    args = parser.parse_args()

    api_base = os.getenv("API_BASE_URL", "http://localhost:8000").rstrip("/")
    login = httpx.post(f"{api_base}/api/auth/login", json={"email": args.email, "password": args.password})
    login.raise_for_status()
    token = login.json()["access_token"]
    res = trigger_traffic_event(api_base, token, args.segment_id, args.severity, args.notes)
    print(res)
