import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { describe, expect, it, vi, beforeEach } from 'vitest';
import { AuthProvider } from '../stores/authStore';
import { AppRoutes } from '../App';

const mockBuses = [
  {
    bus_id: 'b2',
    bus_code: 'MY-102',
    display_name: 'Mysuru Electric Pilot 102',
    vehicle_type: 'Electric Urban Bus (Demo)',
    route_id: 'r2',
    route_code: 'MY-R02',
    route_name: 'City Bus Stand -> Vijayanagar',
    direction: 'OUTBOUND',
    latitude: 12.312,
    longitude: 76.645,
    current_speed: 24.0,
    heading: 295,
    next_stop_id: 's2',
    next_stop_name: 'Vijayanagar Water Tank',
    distance_to_next_stop_m: 1400,
    remaining_route_distance_m: 2200,
    eta_seconds: 300,
    reference_eta_seconds: 300,
    delay_seconds: 0,
    traffic_status: 'NORMAL',
    operational_status: 'ACTIVE',
    is_stale: false,
    last_updated_at: new Date().toISOString(),
    data_source: 'SIMULATED_GPS',
    simulation_flag: true,
  },
];

const mockRoutes = [
  {
    id: 'r2',
    route_code: 'MY-R02',
    route_name: 'City Bus Stand -> Vijayanagar',
    direction: 'OUTBOUND',
    route_geojson: { type: 'LineString', coordinates: [[76.65363, 12.30799], [76.61063, 12.32813]] },
    total_distance: 7550,
    estimated_duration: 1200,
    source_type: 'OSM',
    verification_status: 'CURATED_DEMO_OSRM_VERIFIED',
    is_active: true,
    stops: [],
    assigned_buses: ['MY-102'],
  },
];

describe('Smart Urban Bus Web Platform', () => {
  beforeEach(() => {
    vi.stubGlobal(
      'fetch',
      vi.fn((url: string) => {
        if (url.includes('/api/buses/MY-102/eta')) {
          return Promise.resolve({
            ok: true,
            status: 200,
            json: () => Promise.resolve({ bus_code: 'MY-102', route_code: 'MY-R02', stops: [] }),
          });
        }
        if (url.includes('/api/buses')) {
          return Promise.resolve({ ok: true, status: 200, json: () => Promise.resolve(mockBuses) });
        }
        if (url.includes('/api/routes')) {
          return Promise.resolve({ ok: true, status: 200, json: () => Promise.resolve(mockRoutes) });
        }
        if (url.includes('/api/stops')) {
          return Promise.resolve({ ok: true, status: 200, json: () => Promise.resolve([]) });
        }
        if (url.includes('/api/traffic/events')) {
          return Promise.resolve({ ok: true, status: 200, json: () => Promise.resolve([]) });
        }
        if (url.includes('/api/notifications')) {
          return Promise.resolve({ ok: true, status: 200, json: () => Promise.resolve([]) });
        }
        if (url.includes('/api/simulations/status')) {
          return Promise.resolve({
            ok: true,
            status: 200,
            json: () =>
              Promise.resolve({
                status: 'RUNNING',
                speed_multiplier: 1,
                active_scenario: 'SCENARIO_1_NORMAL',
                gps_disconnected_buses: [],
                updated_at: new Date().toISOString(),
                gps_update_interval_seconds: 15,
                gps_stale_threshold_seconds: 45,
                active_simulated_buses: 5,
                traffic_provider: 'simulation',
                data_source_label: 'SIMULATED_GPS (Demo Only)',
              }),
          });
        }
        if (url.includes('/api/simulations/telemetry/recent')) {
          return Promise.resolve({
            ok: true,
            status: 200,
            json: () =>
              Promise.resolve([
                {
                  id: 't1',
                  timestamp: new Date().toISOString(),
                  bus_code: 'MY-102',
                  route_code: 'MY-R02',
                  latitude: 12.312,
                  longitude: 76.645,
                  speed_kmh: 24.0,
                  heading: 295,
                  source_type: 'SIMULATED_GPS',
                  simulation_flag: true,
                  processing_status: 'PROCESSED',
                },
              ]),
          });
        }
        if (url.includes('/api/traffic/provider-status')) {
          return Promise.resolve({
            ok: true,
            status: 200,
            json: () => Promise.resolve({ active_provider: 'simulation_fallback', fallback_mode: true }),
          });
        }
        if (url.includes('/api/control-centre/overview')) {
          return Promise.resolve({
            ok: true,
            status: 200,
            json: () =>
              Promise.resolve({
                total_buses: 5,
                active_buses: 5,
                delayed_buses: 0,
                stale_buses: 0,
                active_traffic_incidents: 0,
                active_adas_alerts: 1,
                v2i_priority_requests: 2,
                v2i_approved: 2,
                avg_battery_pct: 76.5,
              }),
          });
        }
        if (url.includes('/api/public/overview')) {
          return Promise.resolve({
            ok: true,
            status: 200,
            json: () =>
              Promise.resolve({
                total_buses: 5,
                active_buses: 5,
                inactive_buses: 0,
                delayed_buses: 0,
                stale_buses: 0,
                active_traffic_incidents: 0,
                active_adas_alerts: 1,
                v2i_priority_requests: 2,
                v2i_approved: 2,
                active_ev_sessions: 0,
                avg_battery_pct: 76.5,
              }),
          });
        }
        if (url.includes('/api/public/eta') || url.includes('/api/public/adas/events')) {
          return Promise.resolve({ ok: true, status: 200, json: () => Promise.resolve([]) });
        }
        if (url.includes('/api/public/ev/status')) {
          return Promise.resolve({
            ok: true,
            status: 200,
            json: () => Promise.resolve({ batteries: [], charging_zones: [], recent_sessions: [] }),
          });
        }
        if (url.includes('/api/public/v2i/junctions')) {
          return Promise.resolve({
            ok: true,
            status: 200,
            json: () => Promise.resolve({ junctions: [], recent_requests: [] }),
          });
        }
        if (
          url.includes('/api/control-centre/events') ||
          url.includes('/api/adas/events') ||
          url.includes('/api/v2i/') ||
          url.includes('/api/ev/')
        ) {
          return Promise.resolve({ ok: true, status: 200, json: () => Promise.resolve([]) });
        }
        return Promise.resolve({ ok: true, status: 200, json: () => Promise.resolve({}) });
      })
    );
  });

  it('renders minimal Live Map landing page and allows selecting a bus', async () => {
    render(
      <AuthProvider>
        <MemoryRouter initialEntries={['/']}>
          <AppRoutes />
        </MemoryRouter>
      </AuthProvider>
    );
    expect(screen.getByText(/Mysuru Live Bus Map/i)).toBeInTheDocument();
    await waitFor(() => {
      expect(screen.getAllByText('MY-102').length).toBeGreaterThan(0);
    });
    fireEvent.click(screen.getAllByText('MY-102')[0]);
    await waitFor(() => {
      expect(screen.getByText(/Mysuru Electric Pilot 102/i)).toBeInTheDocument();
      expect(screen.getByText(/SIMULATED DATA/i)).toBeInTheDocument();
    });
  });

  it('renders unified Routes & ETA page', async () => {
    render(
      <AuthProvider>
        <MemoryRouter initialEntries={['/routes']}>
          <AppRoutes />
        </MemoryRouter>
      </AuthProvider>
    );
    expect(screen.getByText(/Routes, Stop Timelines & Live ETA/i)).toBeInTheDocument();
  });

  it('renders Technology page with Simulated Concept disclaimer', () => {
    render(
      <AuthProvider>
        <MemoryRouter initialEntries={['/technology']}>
          <AppRoutes />
        </MemoryRouter>
      </AuthProvider>
    );
    expect(screen.getByText(/Simulated Concept & Future Hardware Disclaimer/i)).toBeInTheDocument();
  });

  it('renders Conference Demo page with 15s Simulation Monitor and GPS table', async () => {
    render(
      <AuthProvider>
        <MemoryRouter initialEntries={['/demo']}>
          <AppRoutes />
        </MemoryRouter>
      </AuthProvider>
    );
    expect(screen.getByText(/Simulation Monitor/i)).toBeInTheDocument();
    await waitFor(() => {
      expect(screen.getByText(/15s \(1x\)/i)).toBeInTheDocument();
      expect(screen.getByText(/PROCESSED/i)).toBeInTheDocument();
    });
  });

  it('renders Central Control Centre dashboard', async () => {
    render(
      <AuthProvider>
        <MemoryRouter initialEntries={['/control-centre']}>
          <AppRoutes />
        </MemoryRouter>
      </AuthProvider>
    );
    expect(screen.getByText(/Central Intelligent Transport Control Centre/i)).toBeInTheDocument();
    await waitFor(() => {
      expect(screen.getByText(/76.5%/i)).toBeInTheDocument();
    });
  });

  it('opens /dashboard publicly without login and protects /admin via /admin/login', async () => {
    render(
      <AuthProvider>
        <MemoryRouter initialEntries={['/dashboard']}>
          <AppRoutes />
        </MemoryRouter>
      </AuthProvider>
    );
    expect(screen.getByText(/Public Smart Corridor Telemetry/i)).toBeInTheDocument();

    render(
      <AuthProvider>
        <MemoryRouter initialEntries={['/admin']}>
          <AppRoutes />
        </MemoryRouter>
      </AuthProvider>
    );
    await waitFor(() => {
      expect(screen.getByText(/Administrator Sign In/i)).toBeInTheDocument();
    });
  });
});
