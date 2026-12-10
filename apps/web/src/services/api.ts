import {
  BusEtaSummary,
  BusStop,
  GpsTelemetryActivity,
  LiveBus,
  NotificationItem,
  RoadSegment,
  RouteItem,
  SimulationState,
  TrafficEvent,
  User,
} from '../types';

const isLocalDevPort =
  typeof window !== 'undefined' &&
  (window.location.port === '5173' || window.location.port === '3000');

export const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL ||
  (isLocalDevPort || typeof window === 'undefined'
    ? 'http://localhost:8000'
    : window.location.origin);

export const WS_BASE_URL =
  import.meta.env.VITE_WS_URL ||
  API_BASE_URL.replace(/^http/, 'ws') + '/ws/live';

function getToken(): string | null {
  return localStorage.getItem('sub_access_token');
}

async function request<T>(
  path: string,
  options: RequestInit = {}
): Promise<T> {
  const token = path.startsWith('/api/public/') ? null : getToken();
  const headers: Record<string, string> = {
    'Content-Type': 'application/json',
    ...(options.headers as Record<string, string> | undefined),
  };
  if (token) {
    headers['Authorization'] = `Bearer ${token}`;
  }
  const resp = await fetch(`${API_BASE_URL}${path}`, {
    ...options,
    headers,
  });
  if (!resp.ok) {
    let detail = `HTTP ${resp.status}`;
    try {
      const err = await resp.json();
      detail = err.detail || JSON.stringify(err);
    } catch {
      // ignore parse failure
    }
    throw new Error(detail);
  }
  if (resp.status === 204) {
    return undefined as T;
  }
  return resp.json() as Promise<T>;
}

export const api = {
  health: () => request<{ status: string; simulation_status: string; websocket_clients: number }>('/health'),

  login: (email: string, password: string) =>
    request<{ access_token: string; refresh_token: string; user: User }>('/api/auth/login', {
      method: 'POST',
      body: JSON.stringify({ email, password }),
    }),

  register: (name: string, email: string, password: string, phone?: string) =>
    request<{ access_token: string; refresh_token: string; user: User }>('/api/auth/register', {
      method: 'POST',
      body: JSON.stringify({ name, email, password, phone }),
    }),

  me: () => request<User>('/api/auth/me'),

  getBuses: (params?: { route_code?: string; search?: string; status?: string }) => {
    const qs = new URLSearchParams();
    if (params?.route_code) qs.set('route_code', params.route_code);
    if (params?.search) qs.set('search', params.search);
    if (params?.status) qs.set('status', params.status);
    const suffix = qs.toString() ? `?${qs.toString()}` : '';
    return request<LiveBus[]>(`/api/buses${suffix}`);
  },

  getBusEta: (busId: string) => request<BusEtaSummary>(`/api/buses/${busId}/eta`),

  createBus: (payload: {
    bus_code: string;
    display_name: string;
    vehicle_type?: string;
    assigned_route_id?: string | null;
    operational_status?: string;
    data_mode?: string;
  }) =>
    request<LiveBus>('/api/admin/buses', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  updateBus: (
    busId: string,
    payload: {
      display_name?: string;
      assigned_route_id?: string;
      operational_status?: string;
    }
  ) =>
    request<LiveBus>(`/api/admin/buses/${busId}`, {
      method: 'PUT',
      body: JSON.stringify(payload),
    }),

  getRoutes: (search?: string) => {
    const qs = search ? `?search=${encodeURIComponent(search)}` : '';
    return request<RouteItem[]>(`/api/routes${qs}`);
  },

  createRoute: (payload: Record<string, any>) =>
    request<RouteItem>('/api/admin/routes', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  getStops: (search?: string) => {
    const qs = search ? `?search=${encodeURIComponent(search)}` : '';
    return request<BusStop[]>(`/api/stops${qs}`);
  },

  getStopDetail: (stopId: string) =>
    request<{ stop: BusStop; routes: any[]; approaching_buses: any[] }>(`/api/stops/${stopId}`),

  createStop: (payload: Record<string, any>) =>
    request<BusStop>('/api/admin/stops', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  getSegments: () => request<RoadSegment[]>('/api/traffic/segments'),

  getTrafficEvents: (activeOnly = false) =>
    request<TrafficEvent[]>(`/api/traffic/events?active_only=${activeOnly}`),

  getTrafficProviderStatus: () =>
    request<{
      configured_provider: string;
      active_provider: string;
      tomtom_configured: boolean;
      here_configured: boolean;
      fallback_mode: boolean;
    }>('/api/traffic/provider-status'),

  syncExternalTraffic: () =>
    request<{
      synced: boolean;
      provider: string;
      reason?: string;
      events_created: number;
      flow_samples: any[];
    }>('/api/traffic/sync-external', { method: 'POST' }),

  createTrafficEvent: (payload: {
    event_type: string;
    severity: 'NORMAL' | 'MODERATE' | 'HEAVY' | 'BLOCKED' | 'RECOVERY';
    affected_segment_id?: string;
    source_type?: string;
    simulation_flag?: boolean;
    notes?: string;
  }) =>
    request<TrafficEvent>('/api/admin/traffic-events', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  resolveTrafficEvent: (eventId: string) =>
    request<TrafficEvent>(`/api/admin/traffic-events/${eventId}/resolve`, {
      method: 'POST',
    }),

  getPredictionAnalytics: () => request<any>('/api/analytics/predictions'),

  getSimulationStatus: () => request<SimulationState>('/api/simulations/status'),

  getRecentTelemetry: (limit = 25) =>
    request<GpsTelemetryActivity[]>(`/api/simulations/telemetry/recent?limit=${limit}`),

  startSimulation: (speed_multiplier = 1.0) =>
    request<SimulationState>('/api/admin/simulations/start', {
      method: 'POST',
      body: JSON.stringify({ speed_multiplier }),
    }),

  pauseSimulation: () =>
    request<SimulationState>('/api/admin/simulations/pause', { method: 'POST' }),

  resumeSimulation: () =>
    request<SimulationState>('/api/admin/simulations/resume', { method: 'POST' }),

  resetSimulation: () =>
    request<SimulationState>('/api/admin/simulations/reset', { method: 'POST' }),

  triggerDemoScenario: (payload: {
    scenario_id:
      | 'SCENARIO_1_NORMAL'
      | 'SCENARIO_2_CONGESTION'
      | 'SCENARIO_3_BLOCKAGE'
      | 'SCENARIO_4_RECOVERY'
      | 'SCENARIO_5_GPS_STALE'
      | 'SCENARIO_6_ADAS_SAFETY'
      | 'SCENARIO_7_V2I_PRIORITY'
      | 'SCENARIO_8_EV_CHARGING'
      | 'SCENARIO_9_INTEGRATED_SMART_CORRIDOR';
    bus_code?: string;
    segment_id?: string;
  }) =>
    request<any>('/api/admin/simulations/scenario', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  // Control Centre & Subsystems (Modules 2, 3, 4, 7)
  getControlCentreOverview: () => request<any>('/api/control-centre/overview'),
  getControlCentreEvents: (limit = 40) => request<any[]>(`/api/control-centre/events?limit=${limit}`),
  getAdasEvents: () => request<any[]>('/api/adas/events'),
  triggerAdasScenario: (bus_code: string, event_type: string) =>
    request<any>('/api/admin/adas/scenarios', {
      method: 'POST',
      body: JSON.stringify({ bus_code, event_type }),
    }),
  resolveAdasEvent: (eventId: string) =>
    request<any>(`/api/admin/adas/events/${eventId}/resolve`, { method: 'POST' }),

  getV2IJunctions: () => request<any[]>('/api/v2i/junctions'),
  getV2IRequests: () => request<any[]>('/api/v2i/requests'),
  triggerV2IScenario: (bus_code: string, junction_code?: string) =>
    request<any>('/api/admin/v2i/scenarios', {
      method: 'POST',
      body: JSON.stringify({ bus_code, junction_code }),
    }),
  decideV2IRequest: (requestId: string, decision: 'APPROVED' | 'REJECTED') =>
    request<any>(`/api/admin/v2i/requests/${requestId}/decision`, {
      method: 'POST',
      body: JSON.stringify({ decision }),
    }),

  getEvBatteries: () => request<any[]>('/api/ev/battery'),
  getEvZones: () => request<any[]>('/api/ev/charging-zones'),
  getEvSessions: () => request<any[]>('/api/ev/sessions'),
  triggerEvScenario: (bus_code: string, zone_code?: string) =>
    request<any>('/api/admin/ev/scenarios', {
      method: 'POST',
      body: JSON.stringify({ bus_code, zone_code, duration_seconds: 90 }),
    }),

  getNotifications: () => request<NotificationItem[]>('/api/notifications?limit=40'),

  createAnnouncement: (payload: {
    title: string;
    message: string;
    route_id?: string | null;
    is_simulation?: boolean;
  }) =>
    request<NotificationItem[]>('/api/notifications/announcements', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  getAdminOverview: () => request<any>('/api/admin/analytics/overview'),
  getAdminRouteAnalytics: () => request<any[]>('/api/admin/analytics/routes'),
  getDataSources: () => request<any>('/api/admin/data-sources'),

  getPublicOverview: () => request<any>('/api/public/overview'),
  getPublicEta: (busCode?: string) =>
    request<any[]>(
      `/api/public/eta${busCode ? `?bus_code=${encodeURIComponent(busCode)}` : ''}`
    ),
  getPublicEvStatus: () => request<any>('/api/public/ev/status'),
  getPublicV2IJunctions: () => request<any>('/api/public/v2i/junctions'),
  getPublicAdasEvents: () => request<any[]>('/api/public/adas/events'),
};
