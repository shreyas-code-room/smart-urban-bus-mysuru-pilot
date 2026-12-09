export interface User {
  id: string;
  name: string;
  email: string;
  phone?: string | null;
  role: 'passenger' | 'operator' | 'admin';
  is_active: boolean;
  created_at: string;
}

export interface BusStop {
  id: string;
  stop_code: string;
  stop_name: string;
  latitude: number;
  longitude: number;
  landmark?: string | null;
  source_type: string;
  verification_status: string;
  is_active: boolean;
}

export interface RouteStop {
  id: string;
  stop_id: string;
  stop_code: string;
  stop_name: string;
  latitude: number;
  longitude: number;
  landmark?: string | null;
  stop_sequence: number;
  dwell_time_seconds: number;
  distance_from_start_m: number;
}

export interface RouteItem {
  id: string;
  route_code: string;
  route_name: string;
  direction: string;
  route_geojson: {
    type: 'LineString';
    coordinates: [number, number][];
  };
  total_distance: number;
  estimated_duration: number;
  source_type: string;
  verification_status: string;
  is_active: boolean;
  stops: RouteStop[];
  assigned_buses: string[];
}

export interface LiveBus {
  bus_id: string;
  bus_code: string;
  display_name: string;
  vehicle_type: string;
  route_id?: string | null;
  route_code?: string | null;
  route_name?: string | null;
  direction?: string | null;
  latitude?: number | null;
  longitude?: number | null;
  current_speed: number;
  heading: number;
  next_stop_id?: string | null;
  next_stop_name?: string | null;
  distance_to_next_stop_m: number;
  remaining_route_distance_m: number;
  eta_seconds?: number | null;
  reference_eta_seconds?: number | null;
  delay_seconds: number;
  traffic_status: 'NORMAL' | 'MODERATE' | 'HEAVY' | 'BLOCKED' | 'RECOVERY' | string;
  operational_status: string;
  is_stale: boolean;
  last_updated_at?: string | null;
  data_source: string;
  simulation_flag: boolean;
}

export interface RoadSegment {
  id: string;
  osm_way_id?: string | null;
  road_name: string;
  road_type: string;
  baseline_speed_kmh: number;
  source_type: string;
  geometry_geojson: {
    type: 'LineString';
    coordinates: [number, number][];
  };
}

export interface TrafficEvent {
  id: string;
  event_type: string;
  severity: 'NORMAL' | 'MODERATE' | 'HEAVY' | 'BLOCKED' | 'RECOVERY';
  affected_segment_id?: string | null;
  road_name?: string | null;
  affected_geojson?: {
    type: 'LineString';
    coordinates: [number, number][];
  } | null;
  started_at: string;
  expected_end_at?: string | null;
  ended_at?: string | null;
  source_type: string;
  simulation_flag: boolean;
  notes?: string | null;
  affected_buses: string[];
}

export interface EtaStopPrediction {
  stop_id: string;
  stop_code: string;
  stop_name: string;
  stop_sequence: number;
  distance_remaining_m: number;
  predicted_arrival: string;
  reference_arrival: string;
  eta_seconds: number;
  reference_eta_seconds: number;
  delay_seconds: number;
  traffic_status: string;
  prediction_method: string;
  model_version: string;
  generated_at: string;
}

export interface BusEtaSummary {
  bus_id: string;
  bus_code: string;
  route_id?: string | null;
  route_code?: string | null;
  current_speed_kmh: number;
  traffic_status: string;
  simulation_flag: boolean;
  stops: EtaStopPrediction[];
}

export interface NotificationItem {
  id: string;
  user_id?: string | null;
  bus_id?: string | null;
  route_id?: string | null;
  stop_id?: string | null;
  event_id?: string | null;
  title: string;
  message: string;
  notification_type: string;
  delivery_status: string;
  is_simulation: boolean;
  sent_at: string;
}

export interface SimulationState {
  status: 'RUNNING' | 'PAUSED' | 'STOPPED';
  speed_multiplier: number;
  active_scenario?: string | null;
  gps_disconnected_buses: string[];
  updated_at: string;
  gps_update_interval_seconds?: number;
  gps_stale_threshold_seconds?: number;
  last_update_at?: string | null;
  next_expected_update_at?: string | null;
  active_simulated_buses?: number;
  traffic_provider?: string;
  data_source_label?: string;
}

export interface GpsTelemetryActivity {
  id: string;
  timestamp: string;
  bus_code: string;
  route_code: string;
  latitude: number;
  longitude: number;
  speed_kmh: number;
  heading: number;
  source_type: string;
  simulation_flag: boolean;
  processing_status: string;
}

export interface WsEnvelope {
  event_id: string;
  event_type: string;
  timestamp: string;
  entity: { type: string; id: string };
  payload: Record<string, any>;
  source: { source_type: string; simulation_flag: boolean };
}
