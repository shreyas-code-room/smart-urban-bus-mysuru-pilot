import uuid
from datetime import datetime, timezone
from typing import Any, Optional

from geoalchemy2 import Geometry
from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.session import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def new_uuid() -> str:
    return str(uuid.uuid4())


def spatial_type(geom_type: str):
    """Uses PostGIS Geometry(SRID=4326) on PostgreSQL and WKT Text on SQLite."""
    return Text().with_variant(
        Geometry(geometry_type=geom_type, srid=4326, spatial_index=False),
        "postgresql",
    )


class User(Base):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    phone: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[str] = mapped_column(String(32), default="passenger", nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )

    subscriptions: Mapped[list["UserSubscription"]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )
    device_tokens: Mapped[list["DeviceToken"]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )


class Route(Base):
    __tablename__ = "routes"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    route_code: Mapped[str] = mapped_column(String(32), unique=True, index=True, nullable=False)
    route_name: Mapped[str] = mapped_column(String(200), nullable=False)
    direction: Mapped[str] = mapped_column(String(64), default="OUTBOUND", nullable=False)
    route_geometry: Mapped[Optional[str]] = mapped_column(spatial_type("LINESTRING"), nullable=True)
    route_geojson: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    total_distance: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    estimated_duration: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    source_type: Mapped[str] = mapped_column(String(48), default="MANUAL_DEMO_DATA", nullable=False)
    verification_status: Mapped[str] = mapped_column(String(48), default="CURATED_DEMO", nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    route_stops: Mapped[list["RouteStop"]] = relationship(
        back_populates="route",
        cascade="all, delete-orphan",
        order_by="RouteStop.stop_sequence",
    )
    buses: Mapped[list["Bus"]] = relationship(back_populates="assigned_route")


class BusStop(Base):
    __tablename__ = "bus_stops"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    stop_code: Mapped[str] = mapped_column(String(32), unique=True, index=True, nullable=False)
    stop_name: Mapped[str] = mapped_column(String(200), nullable=False, index=True)
    location: Mapped[Optional[str]] = mapped_column(spatial_type("POINT"), nullable=True)
    latitude: Mapped[float] = mapped_column(Float, nullable=False)
    longitude: Mapped[float] = mapped_column(Float, nullable=False)
    landmark: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    source_type: Mapped[str] = mapped_column(String(48), default="OSM", nullable=False)
    verification_status: Mapped[str] = mapped_column(String(48), default="VERIFIED_OSM", nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    route_stops: Mapped[list["RouteStop"]] = relationship(back_populates="stop")


class RouteStop(Base):
    __tablename__ = "route_stops"
    __table_args__ = (
        UniqueConstraint("route_id", "stop_sequence", name="uq_route_stop_sequence"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    route_id: Mapped[str] = mapped_column(ForeignKey("routes.id", ondelete="CASCADE"), nullable=False)
    stop_id: Mapped[str] = mapped_column(ForeignKey("bus_stops.id", ondelete="CASCADE"), nullable=False)
    stop_sequence: Mapped[int] = mapped_column(Integer, nullable=False)
    dwell_time_seconds: Mapped[int] = mapped_column(Integer, default=20, nullable=False)
    distance_from_start_m: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)

    route: Mapped["Route"] = relationship(back_populates="route_stops")
    stop: Mapped["BusStop"] = relationship(back_populates="route_stops")


class Bus(Base):
    __tablename__ = "buses"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    bus_code: Mapped[str] = mapped_column(String(32), unique=True, index=True, nullable=False)
    display_name: Mapped[str] = mapped_column(String(120), nullable=False)
    vehicle_type: Mapped[str] = mapped_column(String(64), default="Electric Urban Bus (Demo)", nullable=False)
    assigned_route_id: Mapped[Optional[str]] = mapped_column(
        ForeignKey("routes.id", ondelete="SET NULL"), nullable=True
    )
    operational_status: Mapped[str] = mapped_column(String(32), default="IDLE", nullable=False)
    data_mode: Mapped[str] = mapped_column(String(32), default="SIMULATED_GPS", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    assigned_route: Mapped[Optional["Route"]] = relationship(back_populates="buses")
    live_status: Mapped[Optional["LiveBusStatus"]] = relationship(
        back_populates="bus", uselist=False, cascade="all, delete-orphan"
    )


class BusAssignment(Base):
    __tablename__ = "bus_assignments"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    bus_id: Mapped[str] = mapped_column(ForeignKey("buses.id", ondelete="CASCADE"), nullable=False, index=True)
    route_id: Mapped[str] = mapped_column(ForeignKey("routes.id", ondelete="CASCADE"), nullable=False, index=True)
    assigned_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    unassigned_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)


class GpsLocation(Base):
    __tablename__ = "gps_locations"
    __table_args__ = (
        Index("ix_gps_locations_bus_recorded", "bus_id", "recorded_at"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    bus_id: Mapped[str] = mapped_column(ForeignKey("buses.id", ondelete="CASCADE"), nullable=False, index=True)
    route_id: Mapped[Optional[str]] = mapped_column(
        ForeignKey("routes.id", ondelete="SET NULL"), nullable=True, index=True
    )
    location: Mapped[Optional[str]] = mapped_column(spatial_type("POINT"), nullable=True)
    latitude: Mapped[float] = mapped_column(Float, nullable=False)
    longitude: Mapped[float] = mapped_column(Float, nullable=False)
    speed_kmh: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    heading: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    recorded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    received_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    source_type: Mapped[str] = mapped_column(String(48), default="SIMULATED_GPS", nullable=False)
    simulation_flag: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class LiveBusStatus(Base):
    __tablename__ = "live_bus_status"

    bus_id: Mapped[str] = mapped_column(
        ForeignKey("buses.id", ondelete="CASCADE"), primary_key=True
    )
    latest_location: Mapped[Optional[str]] = mapped_column(spatial_type("POINT"), nullable=True)
    latitude: Mapped[float] = mapped_column(Float, nullable=False)
    longitude: Mapped[float] = mapped_column(Float, nullable=False)
    current_speed: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    heading: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    current_route_segment: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    next_stop_id: Mapped[Optional[str]] = mapped_column(
        ForeignKey("bus_stops.id", ondelete="SET NULL"), nullable=True
    )
    distance_to_next_stop_m: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    remaining_route_distance_m: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    last_updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    operational_status: Mapped[str] = mapped_column(String(32), default="ACTIVE", nullable=False)
    traffic_status: Mapped[str] = mapped_column(String(32), default="NORMAL", nullable=False)
    delay_seconds: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    data_source: Mapped[str] = mapped_column(String(48), default="SIMULATED_GPS", nullable=False)
    simulation_flag: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    bus: Mapped["Bus"] = relationship(back_populates="live_status")
    next_stop: Mapped[Optional["BusStop"]] = relationship()


class RoadSegment(Base):
    __tablename__ = "road_segments"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    osm_way_id: Mapped[Optional[str]] = mapped_column(String(64), index=True, nullable=True)
    geometry: Mapped[Optional[str]] = mapped_column(spatial_type("LINESTRING"), nullable=True)
    geometry_geojson: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    road_name: Mapped[str] = mapped_column(String(200), nullable=False)
    road_type: Mapped[str] = mapped_column(String(64), default="primary", nullable=False)
    baseline_speed_kmh: Mapped[float] = mapped_column(Float, default=32.0, nullable=False)
    source_type: Mapped[str] = mapped_column(String(48), default="OSM", nullable=False)


class TrafficEvent(Base):
    __tablename__ = "traffic_events"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    event_type: Mapped[str] = mapped_column(String(64), nullable=False)
    severity: Mapped[str] = mapped_column(String(32), nullable=False)  # NORMAL, MODERATE, HEAVY, BLOCKED, RECOVERY
    affected_geometry: Mapped[Optional[str]] = mapped_column(spatial_type("LINESTRING"), nullable=True)
    affected_geojson: Mapped[Optional[dict[str, Any]]] = mapped_column(JSON, nullable=True)
    affected_segment_id: Mapped[Optional[str]] = mapped_column(
        ForeignKey("road_segments.id", ondelete="SET NULL"), nullable=True, index=True
    )
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    expected_end_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    ended_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    source_type: Mapped[str] = mapped_column(String(48), default="SIMULATED_TRAFFIC", nullable=False)
    simulation_flag: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    affected_segment: Mapped[Optional["RoadSegment"]] = relationship()


class EtaPrediction(Base):
    __tablename__ = "eta_predictions"
    __table_args__ = (
        Index("ix_eta_bus_stop_generated", "bus_id", "stop_id", "generated_at"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    bus_id: Mapped[str] = mapped_column(ForeignKey("buses.id", ondelete="CASCADE"), nullable=False, index=True)
    route_id: Mapped[Optional[str]] = mapped_column(
        ForeignKey("routes.id", ondelete="SET NULL"), nullable=True
    )
    stop_id: Mapped[str] = mapped_column(ForeignKey("bus_stops.id", ondelete="CASCADE"), nullable=False, index=True)
    predicted_arrival: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    reference_arrival: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    delay_seconds: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    prediction_method: Mapped[str] = mapped_column(String(64), default="TRAFFIC_ADJUSTED_BASELINE", nullable=False)
    model_version: Mapped[str] = mapped_column(String(64), default="v1.0-baseline", nullable=False)
    generated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    quality_status: Mapped[str] = mapped_column(String(32), default="ACTIVE", nullable=False)


class Notification(Base):
    __tablename__ = "notifications"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    user_id: Mapped[Optional[str]] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    bus_id: Mapped[Optional[str]] = mapped_column(
        ForeignKey("buses.id", ondelete="SET NULL"), nullable=True, index=True
    )
    route_id: Mapped[Optional[str]] = mapped_column(
        ForeignKey("routes.id", ondelete="SET NULL"), nullable=True, index=True
    )
    stop_id: Mapped[Optional[str]] = mapped_column(
        ForeignKey("bus_stops.id", ondelete="SET NULL"), nullable=True, index=True
    )
    event_id: Mapped[Optional[str]] = mapped_column(String(128), nullable=True, index=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    notification_type: Mapped[str] = mapped_column(String(48), nullable=False)
    delivery_status: Mapped[str] = mapped_column(String(32), default="SENT_LOCAL_FALLBACK", nullable=False)
    is_simulation: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    sent_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class UserSubscription(Base):
    __tablename__ = "user_subscriptions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    route_id: Mapped[Optional[str]] = mapped_column(
        ForeignKey("routes.id", ondelete="CASCADE"), nullable=True
    )
    stop_id: Mapped[Optional[str]] = mapped_column(
        ForeignKey("bus_stops.id", ondelete="CASCADE"), nullable=True
    )
    bus_id: Mapped[Optional[str]] = mapped_column(
        ForeignKey("buses.id", ondelete="CASCADE"), nullable=True
    )
    notification_preferences: Mapped[dict[str, Any]] = mapped_column(
        JSON,
        default=lambda: {
            "traffic_delay": True,
            "bus_approaching": True,
            "route_diversion": True,
            "recovery": True,
        },
        nullable=False,
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    user: Mapped["User"] = relationship(back_populates="subscriptions")


class DeviceToken(Base):
    __tablename__ = "device_tokens"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    user_id: Mapped[Optional[str]] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=True, index=True
    )
    device_token: Mapped[str] = mapped_column(String(512), unique=True, nullable=False)
    platform: Mapped[str] = mapped_column(String(32), default="android", nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )

    user: Mapped[Optional["User"]] = relationship(back_populates="device_tokens")


class SimulationScenario(Base):
    __tablename__ = "simulation_scenarios"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    scenario_name: Mapped[str] = mapped_column(String(120), unique=True, nullable=False)
    scenario_configuration: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    created_by: Mapped[Optional[str]] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    status: Mapped[str] = mapped_column(String(32), default="READY", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    user_id: Mapped[Optional[str]] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    action: Mapped[str] = mapped_column(String(120), nullable=False)
    entity_type: Mapped[str] = mapped_column(String(64), nullable=False)
    entity_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    event_metadata: Mapped[dict[str, Any]] = mapped_column("metadata", JSON, default=dict, nullable=False)
