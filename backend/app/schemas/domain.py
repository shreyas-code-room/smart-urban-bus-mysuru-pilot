from datetime import datetime
from typing import Any, Literal, Optional
from pydantic import BaseModel, Field, field_validator


SourceType = Literal[
    "OSM",
    "OFFICIAL_TRANSIT",
    "EXTERNAL_TRAFFIC_API",
    "OPERATOR_REPORTED",
    "SIMULATED_GPS",
    "SIMULATED_TRAFFIC",
    "MANUAL_DEMO_DATA",
]

TrafficSeverity = Literal["NORMAL", "MODERATE", "HEAVY", "BLOCKED", "RECOVERY"]
UserRole = Literal["passenger", "operator", "admin"]


# --- Auth ---
class RegisterRequest(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    email: str = Field(min_length=5, max_length=255)
    phone: Optional[str] = Field(default=None, max_length=32)
    password: str = Field(min_length=6, max_length=128)


class LoginRequest(BaseModel):
    email: str
    password: str


class RefreshRequest(BaseModel):
    refresh_token: str


class UserOut(BaseModel):
    id: str
    name: str
    email: str
    phone: Optional[str] = None
    role: str
    is_active: bool
    created_at: datetime

    model_config = {"from_attributes": True}


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    user: UserOut


# --- Stops & Routes ---
class BusStopBase(BaseModel):
    stop_code: str = Field(min_length=2, max_length=32)
    stop_name: str = Field(min_length=2, max_length=200)
    latitude: float = Field(ge=11.5, le=13.5)
    longitude: float = Field(ge=75.5, le=77.8)
    landmark: Optional[str] = None
    source_type: str = "MANUAL_DEMO_DATA"
    verification_status: str = "CURATED_DEMO"
    is_active: bool = True


class BusStopCreate(BusStopBase):
    pass


class BusStopOut(BusStopBase):
    id: str

    model_config = {"from_attributes": True}


class RouteStopIn(BaseModel):
    stop_id: str
    stop_sequence: int = Field(ge=1)
    dwell_time_seconds: int = Field(default=20, ge=0, le=600)
    distance_from_start_m: float = Field(default=0.0, ge=0.0)


class RouteStopOut(BaseModel):
    id: str
    stop_id: str
    stop_code: str
    stop_name: str
    latitude: float
    longitude: float
    landmark: Optional[str] = None
    stop_sequence: int
    dwell_time_seconds: int
    distance_from_start_m: float


class RouteCreate(BaseModel):
    route_code: str = Field(min_length=2, max_length=32)
    route_name: str = Field(min_length=3, max_length=200)
    direction: str = "OUTBOUND"
    route_geojson: dict[str, Any]
    total_distance: float = Field(ge=0.0)
    estimated_duration: int = Field(ge=0)
    source_type: str = "MANUAL_DEMO_DATA"
    verification_status: str = "OPERATOR_CREATED"
    is_active: bool = True
    stops: list[RouteStopIn] = Field(default_factory=list)


class RouteUpdate(BaseModel):
    route_name: Optional[str] = None
    direction: Optional[str] = None
    route_geojson: Optional[dict[str, Any]] = None
    total_distance: Optional[float] = None
    estimated_duration: Optional[int] = None
    is_active: Optional[bool] = None
    stops: Optional[list[RouteStopIn]] = None


class RouteOut(BaseModel):
    id: str
    route_code: str
    route_name: str
    direction: str
    route_geojson: dict[str, Any]
    total_distance: float
    estimated_duration: int
    source_type: str
    verification_status: str
    is_active: bool
    stops: list[RouteStopOut] = Field(default_factory=list)
    assigned_buses: list[str] = Field(default_factory=list)


# --- Buses & Telemetry ---
class BusCreate(BaseModel):
    bus_code: str = Field(min_length=2, max_length=32)
    display_name: str = Field(min_length=2, max_length=120)
    vehicle_type: str = "Electric Urban Bus (Demo)"
    assigned_route_id: Optional[str] = None
    operational_status: str = "IDLE"
    data_mode: str = "SIMULATED_GPS"


class BusUpdate(BaseModel):
    display_name: Optional[str] = None
    vehicle_type: Optional[str] = None
    assigned_route_id: Optional[str] = None
    operational_status: Optional[str] = None
    data_mode: Optional[str] = None


class GpsTelemetryIn(BaseModel):
    bus_id: str  # accepts bus UUID or bus_code (e.g. MY-102)
    route_id: Optional[str] = None  # accepts route UUID or route_code (e.g. MY-R02)
    latitude: float = Field(ge=12.0, le=12.6, description="Mysuru pilot latitude bounds")
    longitude: float = Field(ge=76.3, le=77.0, description="Mysuru pilot longitude bounds")
    speed_kmh: float = Field(ge=0.0, le=110.0)
    heading: float = Field(ge=0.0, le=360.0)
    timestamp: datetime
    source_type: str = "SIMULATED_GPS"
    simulation_flag: bool = True

    @field_validator("source_type")
    @classmethod
    def validate_source_type(cls, v: str) -> str:
        allowed = {"SIMULATED_GPS", "OFFICIAL_TRANSIT", "OPERATOR_REPORTED", "MANUAL_DEMO_DATA"}
        if v not in allowed:
            raise ValueError(f"source_type must be one of {allowed}")
        return v


class LiveBusStatusOut(BaseModel):
    bus_id: str
    bus_code: str
    display_name: str
    vehicle_type: str
    route_id: Optional[str] = None
    route_code: Optional[str] = None
    route_name: Optional[str] = None
    direction: Optional[str] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    current_speed: float = 0.0
    heading: float = 0.0
    next_stop_id: Optional[str] = None
    next_stop_name: Optional[str] = None
    distance_to_next_stop_m: float = 0.0
    remaining_route_distance_m: float = 0.0
    eta_seconds: Optional[int] = None
    reference_eta_seconds: Optional[int] = None
    delay_seconds: int = 0
    traffic_status: str = "NORMAL"
    operational_status: str = "IDLE"
    is_stale: bool = False
    last_updated_at: Optional[datetime] = None
    data_source: str = "SIMULATED_GPS"
    simulation_flag: bool = True


class GpsLocationOut(BaseModel):
    id: str
    bus_id: str
    route_id: Optional[str] = None
    latitude: float
    longitude: float
    speed_kmh: float
    heading: float
    recorded_at: datetime
    received_at: datetime
    source_type: str
    simulation_flag: bool

    model_config = {"from_attributes": True}


# --- Traffic ---
class RoadSegmentOut(BaseModel):
    id: str
    osm_way_id: Optional[str] = None
    road_name: str
    road_type: str
    baseline_speed_kmh: float
    source_type: str
    geometry_geojson: dict[str, Any]

    model_config = {"from_attributes": True}


class TrafficEventCreate(BaseModel):
    event_type: str = Field(min_length=2, max_length=64)
    severity: TrafficSeverity
    affected_segment_id: Optional[str] = None
    affected_geojson: Optional[dict[str, Any]] = None
    expected_end_at: Optional[datetime] = None
    source_type: str = "SIMULATED_TRAFFIC"
    simulation_flag: bool = True
    notes: Optional[str] = None


class TrafficEventUpdate(BaseModel):
    event_type: Optional[str] = None
    severity: Optional[TrafficSeverity] = None
    expected_end_at: Optional[datetime] = None
    notes: Optional[str] = None


class TrafficEventOut(BaseModel):
    id: str
    event_type: str
    severity: str
    affected_segment_id: Optional[str] = None
    road_name: Optional[str] = None
    affected_geojson: Optional[dict[str, Any]] = None
    started_at: datetime
    expected_end_at: Optional[datetime] = None
    ended_at: Optional[datetime] = None
    source_type: str
    simulation_flag: bool
    notes: Optional[str] = None
    affected_buses: list[str] = Field(default_factory=list)


# --- ETA ---
class EtaStopPredictionOut(BaseModel):
    stop_id: str
    stop_code: str
    stop_name: str
    stop_sequence: int
    distance_remaining_m: float
    predicted_arrival: datetime
    reference_arrival: datetime
    eta_seconds: int
    reference_eta_seconds: int
    delay_seconds: int
    traffic_status: str
    prediction_method: str
    model_version: str
    generated_at: datetime


class BusEtaSummaryOut(BaseModel):
    bus_id: str
    bus_code: str
    route_id: Optional[str] = None
    route_code: Optional[str] = None
    current_speed_kmh: float
    traffic_status: str
    simulation_flag: bool
    stops: list[EtaStopPredictionOut] = Field(default_factory=list)


# --- Notifications & Subscriptions ---
class SubscriptionCreate(BaseModel):
    route_id: Optional[str] = None
    stop_id: Optional[str] = None
    bus_id: Optional[str] = None
    notification_preferences: dict[str, bool] = Field(
        default_factory=lambda: {
            "traffic_delay": True,
            "bus_approaching": True,
            "route_diversion": True,
            "recovery": True,
        }
    )


class SubscriptionOut(BaseModel):
    id: str
    user_id: str
    route_id: Optional[str] = None
    stop_id: Optional[str] = None
    bus_id: Optional[str] = None
    notification_preferences: dict[str, Any]
    created_at: datetime

    model_config = {"from_attributes": True}


class DeviceTokenCreate(BaseModel):
    device_token: str = Field(min_length=8, max_length=512)
    platform: Literal["android", "ios", "web"] = "android"


class DeviceTokenOut(BaseModel):
    id: str
    user_id: Optional[str] = None
    device_token: str
    platform: str
    is_active: bool
    updated_at: datetime

    model_config = {"from_attributes": True}


class AnnouncementCreate(BaseModel):
    title: str = Field(min_length=3, max_length=200)
    message: str = Field(min_length=5)
    route_id: Optional[str] = None
    stop_id: Optional[str] = None
    bus_id: Optional[str] = None
    notification_type: str = "OPERATOR_ANNOUNCEMENT"
    is_simulation: bool = True


class NotificationOut(BaseModel):
    id: str
    user_id: Optional[str] = None
    bus_id: Optional[str] = None
    route_id: Optional[str] = None
    stop_id: Optional[str] = None
    event_id: Optional[str] = None
    title: str
    message: str
    notification_type: str
    delivery_status: str
    is_simulation: bool
    sent_at: datetime

    model_config = {"from_attributes": True}


# --- Simulation ---
class SimulationStartRequest(BaseModel):
    speed_multiplier: float = Field(default=1.0, ge=0.5, le=10.0)
    bus_codes: Optional[list[str]] = None
    scenario_name: Optional[str] = None


class SimulationStateOut(BaseModel):
    status: Literal["RUNNING", "PAUSED", "STOPPED"]
    speed_multiplier: float
    active_scenario: Optional[str] = None
    gps_disconnected_buses: list[str] = Field(default_factory=list)
    updated_at: datetime
    gps_update_interval_seconds: float = 15.0
    gps_stale_threshold_seconds: int = 45
    last_update_at: Optional[datetime] = None
    next_expected_update_at: Optional[datetime] = None
    active_simulated_buses: int = 0
    traffic_provider: str = "simulation"
    data_source_label: str = "SIMULATED_GPS (Demo Only)"


class DemoScenarioTriggerRequest(BaseModel):
    scenario_id: Literal[
        "SCENARIO_1_NORMAL",
        "SCENARIO_2_CONGESTION",
        "SCENARIO_3_BLOCKAGE",
        "SCENARIO_4_RECOVERY",
        "SCENARIO_5_GPS_STALE",
        "SCENARIO_6_ADAS_SAFETY",
        "SCENARIO_7_V2I_PRIORITY",
        "SCENARIO_8_EV_CHARGING",
        "SCENARIO_9_INTEGRATED_SMART_CORRIDOR",
    ]
    bus_code: Optional[str] = "MY-102"
    segment_id: Optional[str] = None
