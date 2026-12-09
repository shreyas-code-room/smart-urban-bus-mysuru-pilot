"""Common Simulation Event Envelope persistence and WebSocket broadcast helper."""
from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any, Optional

from sqlalchemy.orm import Session

from app.models.subsystems import SimulationEvent
from app.websocket.manager import ws_manager


async def emit_simulation_event(
    db: Session,
    *,
    event_type: str,
    entity_type: str,
    entity_id: str,
    payload: dict[str, Any],
    source_type: str = "SIMULATION",
    simulation_flag: bool = True,
    severity: Optional[str] = None,
    scenario_id: Optional[str] = None,
    commit: bool = True,
) -> dict[str, Any]:
    event_id = str(uuid.uuid4())
    now = datetime.now(timezone.utc)

    db.add(
        SimulationEvent(
            event_id=event_id,
            event_type=event_type,
            entity_type=entity_type,
            entity_id=entity_id,
            severity=severity,
            source_type=source_type,
            simulation_flag=simulation_flag,
            scenario_id=scenario_id,
            processing_status="PROCESSED",
            payload=payload,
            timestamp=now,
        )
    )
    if commit:
        db.commit()

    enriched_payload = dict(payload)
    if scenario_id:
        enriched_payload["scenario_id"] = scenario_id

    return await ws_manager.broadcast_event(
        event_type=event_type,
        entity_type=entity_type,
        entity_id=entity_id,
        payload=enriched_payload,
        source_type=source_type,
        simulation_flag=simulation_flag,
    )
