"""
Traffic Provider Adapter Interface (`services/traffic-simulator/providers.py`).
Supports TomTom Traffic API, HERE Traffic API, optional SUMO/TraCI adapter,
and local SimulatedTrafficProvider fallback when no external API keys are set.
"""
from __future__ import annotations

import os
from abc import ABC, abstractmethod
from typing import Any

import httpx


class TrafficProvider(ABC):
    @abstractmethod
    def get_traffic_flow(self, lat: float, lon: float) -> dict[str, Any]:
        raise NotImplementedError

    @abstractmethod
    def get_traffic_incidents(self, bbox: tuple[float, float, float, float]) -> list[dict[str, Any]]:
        raise NotImplementedError

    @abstractmethod
    def get_segment_conditions(self, segment_id: str) -> dict[str, Any]:
        raise NotImplementedError


class SimulatedTrafficProvider(TrafficProvider):
    def get_traffic_flow(self, lat: float, lon: float) -> dict[str, Any]:
        return {
            "source_type": "SIMULATED_TRAFFIC",
            "simulation_flag": True,
            "current_speed_kmh": 26.0,
            "free_flow_speed_kmh": 30.0,
            "confidence": 1.0,
            "lat": lat,
            "lon": lon,
        }

    def get_traffic_incidents(self, bbox: tuple[float, float, float, float]) -> list[dict[str, Any]]:
        return []

    def get_segment_conditions(self, segment_id: str) -> dict[str, Any]:
        return {
            "segment_id": segment_id,
            "severity": "NORMAL",
            "source_type": "SIMULATED_TRAFFIC",
            "simulation_flag": True,
        }


class TomTomTrafficProvider(TrafficProvider):
    def __init__(self, api_key: str) -> None:
        self.api_key = api_key

    def get_traffic_flow(self, lat: float, lon: float) -> dict[str, Any]:
        url = "https://api.tomtom.com/traffic/services/4/flowSegmentData/absolute/10/json"
        resp = httpx.get(url, params={"key": self.api_key, "point": f"{lat},{lon}"}, timeout=10.0)
        resp.raise_for_status()
        data = resp.json().get("flowSegmentData", {})
        return {
            "source_type": "EXTERNAL_TRAFFIC_API",
            "provider": "tomtom",
            "simulation_flag": False,
            "current_speed_kmh": data.get("currentSpeed", 25.0),
            "free_flow_speed_kmh": data.get("freeFlowSpeed", 30.0),
            "confidence": data.get("confidence", 0.5),
        }

    def get_traffic_incidents(self, bbox: tuple[float, float, float, float]) -> list[dict[str, Any]]:
        s, w, n, e = bbox
        url = "https://api.tomtom.com/traffic/services/5/incidentDetails"
        resp = httpx.get(url, params={"key": self.api_key, "bbox": f"{w},{s},{e},{n}"}, timeout=10.0)
        resp.raise_for_status()
        return resp.json().get("incidents", [])

    def get_segment_conditions(self, segment_id: str) -> dict[str, Any]:
        return {"segment_id": segment_id, "provider": "tomtom", "source_type": "EXTERNAL_TRAFFIC_API"}


class HereTrafficProvider(TrafficProvider):
    def __init__(self, api_key: str) -> None:
        self.api_key = api_key

    def get_traffic_flow(self, lat: float, lon: float) -> dict[str, Any]:
        url = "https://data.traffic.hereapi.com/v7/flow"
        resp = httpx.get(
            url,
            params={"apiKey": self.api_key, "in": f"circle:{lat},{lon};r=500"},
            timeout=10.0,
        )
        resp.raise_for_status()
        return {"source_type": "EXTERNAL_TRAFFIC_API", "provider": "here", "raw": resp.json()}

    def get_traffic_incidents(self, bbox: tuple[float, float, float, float]) -> list[dict[str, Any]]:
        s, w, n, e = bbox
        url = "https://data.traffic.hereapi.com/v7/incidents"
        resp = httpx.get(url, params={"apiKey": self.api_key, "in": f"bbox:{w},{s},{e},{n}"}, timeout=10.0)
        resp.raise_for_status()
        return resp.json().get("results", [])

    def get_segment_conditions(self, segment_id: str) -> dict[str, Any]:
        return {"segment_id": segment_id, "provider": "here", "source_type": "EXTERNAL_TRAFFIC_API"}


def get_traffic_provider() -> TrafficProvider:
    provider = os.getenv("TRAFFIC_PROVIDER", "simulation").lower()
    tomtom_key = os.getenv("TOMTOM_API_KEY", "").strip()
    here_key = os.getenv("HERE_API_KEY", "").strip()
    if provider == "tomtom" and tomtom_key:
        return TomTomTrafficProvider(tomtom_key)
    if provider == "here" and here_key:
        return HereTrafficProvider(here_key)
    return SimulatedTrafficProvider()
