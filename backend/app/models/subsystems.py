from datetime import datetime
from typing import Any, Optional

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.database.session import Base
from app.models.domain import new_uuid, utcnow


class AdasEvent(Base):
    __tablename__ = "adas_events"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    bus_id: Mapped[str] = mapped_column(ForeignKey("buses.id", ondelete="CASCADE"), nullable=False, index=True)
    bus_code: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    event_type: Mapped[str] = mapped_column(String(64), nullable=False)
    severity: Mapped[str] = mapped_column(String(24), nullable=False)  # LOW, MEDIUM, HIGH, CRITICAL
    warning_message: Mapped[str] = mapped_column(Text, nullable=False)
    latitude: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    longitude: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    speed_kmh: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    status: Mapped[str] = mapped_column(String(24), default="ACTIVE", nullable=False)
    source_type: Mapped[str] = mapped_column(String(48), default="SIMULATED_ADAS", nullable=False)
    simulation_flag: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    scenario_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    resolved_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    event_metadata: Mapped[dict[str, Any]] = mapped_column("metadata", JSON, default=dict, nullable=False)


class Junction(Base):
    __tablename__ = "junctions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    junction_code: Mapped[str] = mapped_column(String(32), unique=True, index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    latitude: Mapped[float] = mapped_column(Float, nullable=False)
    longitude: Mapped[float] = mapped_column(Float, nullable=False)
    rsu_id: Mapped[str] = mapped_column(String(48), nullable=False)
    route_codes: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    source_type: Mapped[str] = mapped_column(String(48), default="SIMULATED_V2I", nullable=False)
    simulation_flag: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class TrafficSignal(Base):
    __tablename__ = "traffic_signals"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    junction_id: Mapped[str] = mapped_column(
        ForeignKey("junctions.id", ondelete="CASCADE"), unique=True, nullable=False
    )
    current_phase: Mapped[str] = mapped_column(String(32), default="GREEN_MAIN", nullable=False)
    phase_duration_s: Mapped[int] = mapped_column(Integer, default=30, nullable=False)
    priority_active: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    last_changed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class V2IRequest(Base):
    __tablename__ = "v2i_requests"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    junction_id: Mapped[str] = mapped_column(
        ForeignKey("junctions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    bus_id: Mapped[str] = mapped_column(ForeignKey("buses.id", ondelete="CASCADE"), nullable=False, index=True)
    bus_code: Mapped[str] = mapped_column(String(32), nullable=False)
    route_code: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    request_type: Mapped[str] = mapped_column(String(48), default="TRANSIT_SIGNAL_PRIORITY", nullable=False)
    status: Mapped[str] = mapped_column(String(24), default="REQUESTED", nullable=False)  # REQUESTED, APPROVED, REJECTED
    reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    eta_gain_seconds: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    source_type: Mapped[str] = mapped_column(String(48), default="SIMULATED_V2I", nullable=False)
    simulation_flag: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    scenario_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    requested_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    decided_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)


class V2IEvent(Base):
    __tablename__ = "v2i_events"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    junction_id: Mapped[str] = mapped_column(
        ForeignKey("junctions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    bus_code: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    event_type: Mapped[str] = mapped_column(String(64), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    signal_phase: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    source_type: Mapped[str] = mapped_column(String(48), default="SIMULATED_V2I", nullable=False)
    simulation_flag: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    scenario_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class ChargingZone(Base):
    __tablename__ = "charging_zones"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    zone_code: Mapped[str] = mapped_column(String(32), unique=True, index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    charging_type: Mapped[str] = mapped_column(String(48), default="OPPORTUNITY_INDUCTIVE", nullable=False)
    power_kw: Mapped[float] = mapped_column(Float, default=150.0, nullable=False)
    latitude: Mapped[float] = mapped_column(Float, nullable=False)
    longitude: Mapped[float] = mapped_column(Float, nullable=False)
    radius_m: Mapped[float] = mapped_column(Float, default=180.0, nullable=False)
    route_code: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    source_type: Mapped[str] = mapped_column(String(48), default="SIMULATED_EV", nullable=False)
    simulation_flag: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class BusBatteryStatus(Base):
    __tablename__ = "bus_battery_status"

    bus_id: Mapped[str] = mapped_column(ForeignKey("buses.id", ondelete="CASCADE"), primary_key=True)
    bus_code: Mapped[str] = mapped_column(String(32), unique=True, nullable=False)
    battery_pct: Mapped[float] = mapped_column(Float, default=78.0, nullable=False)
    capacity_kwh: Mapped[float] = mapped_column(Float, default=220.0, nullable=False)
    estimated_range_km: Mapped[float] = mapped_column(Float, default=140.0, nullable=False)
    charging_state: Mapped[str] = mapped_column(String(24), default="DISCHARGING", nullable=False)
    active_zone_id: Mapped[Optional[str]] = mapped_column(
        ForeignKey("charging_zones.id", ondelete="SET NULL"), nullable=True
    )
    last_updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    source_type: Mapped[str] = mapped_column(String(48), default="SIMULATED_EV", nullable=False)
    simulation_flag: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class ChargingSession(Base):
    __tablename__ = "charging_sessions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    bus_id: Mapped[str] = mapped_column(ForeignKey("buses.id", ondelete="CASCADE"), nullable=False, index=True)
    bus_code: Mapped[str] = mapped_column(String(32), nullable=False)
    zone_id: Mapped[str] = mapped_column(
        ForeignKey("charging_zones.id", ondelete="CASCADE"), nullable=False, index=True
    )
    zone_code: Mapped[str] = mapped_column(String(32), nullable=False)
    charging_type: Mapped[str] = mapped_column(String(48), default="OPPORTUNITY_INDUCTIVE", nullable=False)
    power_kw: Mapped[float] = mapped_column(Float, default=150.0, nullable=False)
    start_battery_pct: Mapped[float] = mapped_column(Float, nullable=False)
    current_battery_pct: Mapped[float] = mapped_column(Float, nullable=False)
    energy_delivered_kwh: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    duration_seconds: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    status: Mapped[str] = mapped_column(String(24), default="ACTIVE", nullable=False)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    ended_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    source_type: Mapped[str] = mapped_column(String(48), default="SIMULATED_EV", nullable=False)
    simulation_flag: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    scenario_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)


class EnergyRecord(Base):
    __tablename__ = "energy_records"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    bus_id: Mapped[str] = mapped_column(ForeignKey("buses.id", ondelete="CASCADE"), nullable=False, index=True)
    bus_code: Mapped[str] = mapped_column(String(32), nullable=False)
    distance_m: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    energy_consumed_kwh: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    energy_charged_kwh: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    battery_pct: Mapped[float] = mapped_column(Float, default=75.0, nullable=False)
    recorded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    source_type: Mapped[str] = mapped_column(String(48), default="SIMULATED_EV", nullable=False)
    simulation_flag: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class SimulationEvent(Base):
    __tablename__ = "simulation_events"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    event_id: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    event_type: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    entity_type: Mapped[str] = mapped_column(String(48), nullable=False)
    entity_id: Mapped[str] = mapped_column(String(64), nullable=False)
    severity: Mapped[Optional[str]] = mapped_column(String(24), nullable=True)
    source_type: Mapped[str] = mapped_column(String(48), default="SIMULATION", nullable=False)
    simulation_flag: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    scenario_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    processing_status: Mapped[str] = mapped_column(String(32), default="PROCESSED", nullable=False)
    payload: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class TransitImportJob(Base):
    __tablename__ = "transit_import_jobs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    dataset_type: Mapped[str] = mapped_column(String(32), nullable=False)
    source_type: Mapped[str] = mapped_column(String(48), nullable=False)
    verification_status: Mapped[str] = mapped_column(String(48), nullable=False)
    records_processed: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    records_rejected: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="COMPLETED", nullable=False)
    errors: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    created_by: Mapped[Optional[str]] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
