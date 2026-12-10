import React, { useCallback, useEffect, useState } from 'react';
import { Navigate } from 'react-router-dom';
import {
  Activity,
  Bell,
  Bus,
  Database,
  Pause,
  Play,
  Plus,
  RotateCcw,
  Route as RouteIcon,
  ShieldAlert,
} from 'lucide-react';
import { api } from '../../services/api';
import { useAuth } from '../../stores/authStore';
import { DataSourceBadge } from '../../components/DataSourceBadge';
import { PageHeader } from '../../components/PageHeader';
import {
  LiveBus,
  NotificationItem,
  RoadSegment,
  RouteItem,
  SimulationState,
  TrafficEvent,
} from '../../types';

export const OperatorDashboardPage: React.FC = () => {
  const { user, loading } = useAuth();
  const [overview, setOverview] = useState<any>(null);
  const [buses, setBuses] = useState<LiveBus[]>([]);
  const [routes, setRoutes] = useState<RouteItem[]>([]);
  const [segments, setSegments] = useState<RoadSegment[]>([]);
  const [events, setEvents] = useState<TrafficEvent[]>([]);
  const [notifications, setNotifications] = useState<NotificationItem[]>([]);
  const [routeAnalytics, setRouteAnalytics] = useState<any[]>([]);
  const [dataSources, setDataSources] = useState<any>(null);
  const [simState, setSimState] = useState<SimulationState | null>(null);
  const [tab, setTab] = useState<
    'fleet' | 'traffic' | 'simulation' | 'notifications' | 'routes' | 'analytics' | 'sources'
  >('fleet');
  const [feedback, setFeedback] = useState<string | null>(null);

  const [newBusCode, setNewBusCode] = useState('');
  const [newBusName, setNewBusName] = useState('');
  const [newBusRoute, setNewBusRoute] = useState('MY-R01');

  const [trafficSegmentId, setTrafficSegmentId] = useState('');
  const [trafficSeverity, setTrafficSeverity] = useState<'MODERATE' | 'HEAVY' | 'BLOCKED'>('HEAVY');
  const [trafficNotes, setTrafficNotes] = useState('');

  const [annTitle, setAnnTitle] = useState('');
  const [annMessage, setAnnMessage] = useState('');
  const [annRouteId, setAnnRouteId] = useState('');

  const [speedMult, setSpeedMult] = useState(1);

  const loadAll = useCallback(async () => {
    try {
      const [ov, b, r, seg, ev, notifs, ra, ds, sim] = await Promise.all([
        api.getAdminOverview(),
        api.getBuses(),
        api.getRoutes(),
        api.getSegments(),
        api.getTrafficEvents(false),
        api.getNotifications(),
        api.getAdminRouteAnalytics(),
        api.getDataSources(),
        api.getSimulationStatus(),
      ]);
      setOverview(ov);
      setBuses(b);
      setRoutes(r);
      setSegments(seg);
      if (!trafficSegmentId && seg.length > 0) setTrafficSegmentId(seg[0].id);
      setEvents(ev);
      setNotifications(notifs);
      setRouteAnalytics(ra);
      setDataSources(ds);
      setSimState(sim);
      setSpeedMult(sim.speed_multiplier);
    } catch {
      // handled per action
    }
  }, [trafficSegmentId]);

  useEffect(() => {
    if (user && (user.role === 'admin' || user.role === 'operator')) {
      loadAll();
    }
  }, [user, loadAll]);

  if (loading) {
    return <div className="p-12 text-center text-sm text-slate-500">Checking credentials...</div>;
  }
  if (!user || (user.role !== 'admin' && user.role !== 'operator')) {
    return <Navigate to="/admin/login" replace />;
  }

  const handleAddBus = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await api.createBus({
        bus_code: newBusCode.trim().toUpperCase(),
        display_name: newBusName.trim(),
        assigned_route_id: newBusRoute,
      });
      setNewBusCode('');
      setNewBusName('');
      setFeedback('Demo bus added and assigned successfully.');
      loadAll();
    } catch (err: any) {
      setFeedback(`Error: ${err.message}`);
    }
  };

  const handleCreateTraffic = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await api.createTrafficEvent({
        event_type: trafficSeverity === 'BLOCKED' ? 'ROAD_BLOCKAGE' : 'TRAFFIC_CONGESTION',
        severity: trafficSeverity,
        affected_segment_id: trafficSegmentId,
        source_type: 'OPERATOR_REPORTED',
        simulation_flag: true,
        notes: trafficNotes || `Operator-triggered ${trafficSeverity} condition`,
      });
      setTrafficNotes('');
      setFeedback('Traffic event created; impacted bus ETAs & notifications updated.');
      loadAll();
    } catch (err: any) {
      setFeedback(`Error: ${err.message}`);
    }
  };

  const handleResolveTraffic = async (id: string) => {
    try {
      await api.resolveTrafficEvent(id);
      setFeedback('Traffic event resolved and recovery notifications evaluated.');
      loadAll();
    } catch (err: any) {
      setFeedback(`Error: ${err.message}`);
    }
  };

  const handleSendAnnouncement = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await api.createAnnouncement({
        title: annTitle,
        message: annMessage,
        route_id: annRouteId || null,
        is_simulation: true,
      });
      setAnnTitle('');
      setAnnMessage('');
      setFeedback('Announcement dispatched.');
      loadAll();
    } catch (err: any) {
      setFeedback(`Error: ${err.message}`);
    }
  };

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8 space-y-6">
      <PageHeader
        eyebrow="Control Center"
        title="Central Operator & Admin Dashboard"
        description={`Signed in as ${user.name} (${user.role.toUpperCase()}) • Mysuru Pilot Operations`}
        rightSlot={
          <DataSourceBadge
            sourceType="SIMULATED_GPS"
            simulationFlag={true}
            labelOverride="PILOT CONTROL MODE"
          />
        }
      />

      {feedback && (
        <div className="px-4 py-3.5 rounded-xl bg-teal-50 border border-teal-200 text-teal-900 text-sm flex items-center justify-between gap-4 shadow-sm">
          <span className="font-medium">{feedback}</span>
          <button onClick={() => setFeedback(null)} className="text-xs font-bold underline shrink-0">
            Dismiss
          </button>
        </div>
      )}

      {/* Summary KPI Grid */}
      {overview && (
        <div className="grid grid-cols-2 sm:grid-cols-4 lg:grid-cols-7 gap-3.5">
          {[
            { label: 'Total Buses', value: overview.total_buses, accent: 'border-t-navy-900' },
            { label: 'Active', value: overview.active_buses, accent: 'border-t-teal-500' },
            { label: 'Delayed', value: overview.delayed_buses, accent: 'border-t-amber-500' },
            { label: 'Stale/Offline', value: overview.stale_buses, accent: 'border-t-slate-500' },
            { label: 'Routes', value: overview.configured_routes, accent: 'border-t-sky-500' },
            { label: 'Incidents', value: overview.active_traffic_incidents, accent: 'border-t-red-500' },
            { label: 'Alerts Sent', value: overview.notifications_sent, accent: 'border-t-emerald-500' },
          ].map((c) => (
            <div
              key={c.label}
              className={`bg-white rounded-2xl border border-slate-200/90 border-t-4 ${c.accent} p-4 shadow-sm`}
            >
              <div className="text-[11px] font-bold uppercase tracking-wider text-slate-500">
                {c.label}
              </div>
              <div className="font-display text-2xl font-bold text-navy-900 mt-1 tabular-nums">
                {c.value}
              </div>
            </div>
          ))}
        </div>
      )}

      {/* Tab Bar */}
      <div className="bg-white rounded-2xl border border-slate-200/90 p-2 flex flex-wrap gap-1.5 shadow-sm">
        {[
          ['fleet', 'Fleet Management', Bus],
          ['traffic', 'Traffic Management', ShieldAlert],
          ['simulation', 'Simulation Control', Activity],
          ['notifications', 'Notifications', Bell],
          ['routes', 'Routes', RouteIcon],
          ['analytics', 'Analytics', Activity],
          ['sources', 'Data Sources', Database],
        ].map(([id, label, Icon]: any) => (
          <button
            key={id}
            type="button"
            onClick={() => setTab(id)}
            className={`inline-flex items-center gap-2 px-4 py-2.5 rounded-xl text-xs font-bold transition-colors ${
              tab === id
                ? 'bg-navy-900 text-white shadow-sm'
                : 'text-slate-600 hover:bg-slate-100 hover:text-navy-900'
            }`}
          >
            <Icon className="w-3.5 h-3.5" />
            {label}
          </button>
        ))}
      </div>

      {/* Fleet Tab */}
      {tab === 'fleet' && (
        <div className="grid lg:grid-cols-12 gap-6 items-start">
          <form
            onSubmit={handleAddBus}
            className="lg:col-span-4 bg-white rounded-2xl border border-slate-200/90 p-6 shadow-sm space-y-4"
          >
            <h2 className="font-display text-base font-bold text-navy-900 flex items-center gap-2">
              <Plus className="w-4 h-4 text-teal-600" />
              Add Demonstration Bus
            </h2>
            <input
              type="text"
              required
              placeholder="Bus Code (e.g. MY-106)"
              value={newBusCode}
              onChange={(e) => setNewBusCode(e.target.value)}
              className="w-full px-3.5 py-2.5 text-sm border border-slate-200 rounded-xl"
            />
            <input
              type="text"
              required
              placeholder="Display Name"
              value={newBusName}
              onChange={(e) => setNewBusName(e.target.value)}
              className="w-full px-3.5 py-2.5 text-sm border border-slate-200 rounded-xl"
            />
            <select
              value={newBusRoute}
              onChange={(e) => setNewBusRoute(e.target.value)}
              className="w-full px-3.5 py-2.5 text-sm border border-slate-200 rounded-xl bg-white"
            >
              {routes.map((r) => (
                <option key={r.id} value={r.route_code}>
                  {r.route_code} — {r.route_name}
                </option>
              ))}
            </select>
            <button
              type="submit"
              className="w-full py-2.5 rounded-xl bg-teal-600 hover:bg-teal-700 text-white text-sm font-bold shadow-sm transition-colors"
            >
              Register Demo Bus
            </button>
          </form>

          <div className="lg:col-span-8 bg-white rounded-2xl border border-slate-200/90 p-6 shadow-sm overflow-x-auto">
            <table className="w-full text-sm text-left">
              <thead>
                <tr className="border-b border-slate-200 text-[11px] uppercase tracking-wider text-slate-500">
                  <th className="py-3 pr-4">Bus</th>
                  <th className="py-3 pr-4">Route</th>
                  <th className="py-3 pr-4">Status</th>
                  <th className="py-3 pr-4">Speed</th>
                  <th className="py-3 pr-4">Traffic</th>
                  <th className="py-3">Reassign Route</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 tabular-nums">
                {buses.map((b) => (
                  <tr key={b.bus_code} className="hover:bg-slate-50/80">
                    <td className="py-3 pr-4 font-bold text-navy-900">{b.bus_code}</td>
                    <td className="py-3 pr-4 text-slate-600">{b.route_code || 'None'}</td>
                    <td className="py-3 pr-4">
                      <span className="px-2.5 py-0.5 rounded-full text-xs font-bold bg-slate-100 text-slate-700">
                        {b.is_stale ? 'STALE' : b.operational_status}
                      </span>
                    </td>
                    <td className="py-3 pr-4">{b.current_speed.toFixed(1)} km/h</td>
                    <td className="py-3 pr-4 font-semibold">{b.traffic_status}</td>
                    <td className="py-3">
                      <select
                        value={b.route_code || ''}
                        onChange={async (e) => {
                          await api.updateBus(b.bus_code, { assigned_route_id: e.target.value });
                          loadAll();
                        }}
                        className="px-2.5 py-1.5 text-xs border border-slate-200 rounded-lg bg-white"
                      >
                        {routes.map((r) => (
                          <option key={r.id} value={r.route_code}>
                            {r.route_code}
                          </option>
                        ))}
                      </select>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* Traffic Tab */}
      {tab === 'traffic' && (
        <div className="grid lg:grid-cols-12 gap-6 items-start">
          <form
            onSubmit={handleCreateTraffic}
            className="lg:col-span-4 bg-white rounded-2xl border border-slate-200/90 p-6 shadow-sm space-y-4"
          >
            <h2 className="font-display text-base font-bold text-navy-900">
              Create Traffic Condition
            </h2>
            <select
              value={trafficSegmentId}
              onChange={(e) => setTrafficSegmentId(e.target.value)}
              className="w-full px-3.5 py-2.5 text-sm border border-slate-200 rounded-xl bg-white"
            >
              {segments.map((s) => (
                <option key={s.id} value={s.id}>
                  {s.id} — {s.road_name}
                </option>
              ))}
            </select>
            <select
              value={trafficSeverity}
              onChange={(e) => setTrafficSeverity(e.target.value as any)}
              className="w-full px-3.5 py-2.5 text-sm border border-slate-200 rounded-xl bg-white"
            >
              <option value="MODERATE">MODERATE</option>
              <option value="HEAVY">HEAVY</option>
              <option value="BLOCKED">BLOCKED</option>
            </select>
            <textarea
              placeholder="Operator notes..."
              value={trafficNotes}
              onChange={(e) => setTrafficNotes(e.target.value)}
              className="w-full px-3.5 py-2.5 text-sm border border-slate-200 rounded-xl"
              rows={3}
            />
            <button
              type="submit"
              className="w-full py-2.5 rounded-xl bg-red-600 hover:bg-red-700 text-white text-sm font-bold shadow-sm transition-colors"
            >
              Apply Traffic Event
            </button>
          </form>

          <div className="lg:col-span-8 space-y-3.5">
            {events.map((ev) => (
              <div
                key={ev.id}
                className="bg-white rounded-2xl border border-slate-200/90 p-5 flex flex-wrap items-center justify-between gap-4 shadow-sm"
              >
                <div className="space-y-1">
                  <div className="font-bold text-navy-900 text-sm">
                    {ev.event_type} • <span className="text-red-600">{ev.severity}</span>
                  </div>
                  <div className="text-xs text-slate-500">
                    {ev.road_name || ev.affected_segment_id} • Impacted:{' '}
                    <strong className="text-navy-900">
                      {ev.affected_buses.join(', ') || 'None'}
                    </strong>
                  </div>
                </div>
                {!ev.ended_at ? (
                  <button
                    type="button"
                    onClick={() => handleResolveTraffic(ev.id)}
                    className="px-4 py-2 rounded-xl bg-emerald-600 hover:bg-emerald-700 text-white text-xs font-bold shadow-sm"
                  >
                    Resolve & Recover
                  </button>
                ) : (
                  <span className="px-3 py-1 rounded-full bg-emerald-50 text-emerald-700 text-xs font-bold border border-emerald-200">
                    Resolved
                  </span>
                )}
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Simulation Control Tab */}
      {tab === 'simulation' && (
        <div className="bg-white rounded-2xl border border-slate-200/90 p-6 sm:p-8 shadow-sm space-y-6">
          <div className="flex flex-wrap items-center justify-between gap-4 border-b border-slate-100 pb-5">
            <div className="space-y-1">
              <h2 className="font-display text-lg font-bold text-navy-900">
                GPS & Traffic Simulation Engine Control
              </h2>
              <p className="text-xs text-slate-500">
                Status: <strong className="text-navy-900">{simState?.status || 'RUNNING'}</strong> •
                Speed: <strong className="text-navy-900">{simState?.speed_multiplier || 1}x</strong> •
                Scenario: <strong className="text-navy-900">{simState?.active_scenario || 'NORMAL'}</strong>
              </p>
            </div>
            <div className="flex flex-wrap gap-2.5">
              <button
                type="button"
                onClick={async () => {
                  await api.startSimulation(speedMult);
                  loadAll();
                }}
                className="inline-flex items-center gap-1.5 px-4 py-2.5 rounded-xl bg-teal-600 hover:bg-teal-700 text-white text-xs font-bold shadow-sm"
              >
                <Play className="w-3.5 h-3.5" /> Start
              </button>
              <button
                type="button"
                onClick={async () => {
                  await api.pauseSimulation();
                  loadAll();
                }}
                className="inline-flex items-center gap-1.5 px-4 py-2.5 rounded-xl bg-amber-500 hover:bg-amber-600 text-white text-xs font-bold shadow-sm"
              >
                <Pause className="w-3.5 h-3.5" /> Pause
              </button>
              <button
                type="button"
                onClick={async () => {
                  await api.resumeSimulation();
                  loadAll();
                }}
                className="inline-flex items-center gap-1.5 px-4 py-2.5 rounded-xl bg-navy-800 hover:bg-navy-700 text-white text-xs font-bold shadow-sm"
              >
                Resume
              </button>
              <button
                type="button"
                onClick={async () => {
                  await api.resetSimulation();
                  loadAll();
                }}
                className="inline-flex items-center gap-1.5 px-4 py-2.5 rounded-xl bg-slate-100 hover:bg-slate-200 text-navy-900 text-xs font-bold border border-slate-200"
              >
                <RotateCcw className="w-3.5 h-3.5" /> Reset Positions
              </button>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-3">
            <span className="text-xs font-bold uppercase tracking-wider text-slate-500">
              Speed Multiplier:
            </span>
            {[1, 2, 5, 10].map((m) => (
              <button
                key={m}
                type="button"
                onClick={async () => {
                  setSpeedMult(m);
                  await api.startSimulation(m);
                  loadAll();
                }}
                className={`px-4 py-2 rounded-xl text-xs font-bold border transition-colors ${
                  speedMult === m
                    ? 'bg-teal-600 text-white border-teal-600 shadow-sm'
                    : 'bg-slate-50 text-slate-700 border-slate-200 hover:bg-slate-100'
                }`}
              >
                {m}x
              </button>
            ))}
          </div>
        </div>
      )}

      {/* Notifications Tab */}
      {tab === 'notifications' && (
        <div className="grid lg:grid-cols-12 gap-6 items-start">
          <form
            onSubmit={handleSendAnnouncement}
            className="lg:col-span-4 bg-white rounded-2xl border border-slate-200/90 p-6 shadow-sm space-y-4"
          >
            <h2 className="font-display text-base font-bold text-navy-900">Service Announcement</h2>
            <input
              type="text"
              required
              placeholder="Announcement Title"
              value={annTitle}
              onChange={(e) => setAnnTitle(e.target.value)}
              className="w-full px-3.5 py-2.5 text-sm border border-slate-200 rounded-xl"
            />
            <select
              value={annRouteId}
              onChange={(e) => setAnnRouteId(e.target.value)}
              className="w-full px-3.5 py-2.5 text-sm border border-slate-200 rounded-xl bg-white"
            >
              <option value="">All Subscribed Passengers</option>
              {routes.map((r) => (
                <option key={r.id} value={r.id}>
                  {r.route_code} — {r.route_name}
                </option>
              ))}
            </select>
            <textarea
              required
              placeholder="Message..."
              value={annMessage}
              onChange={(e) => setAnnMessage(e.target.value)}
              className="w-full px-3.5 py-2.5 text-sm border border-slate-200 rounded-xl"
              rows={3}
            />
            <button
              type="submit"
              className="w-full py-2.5 rounded-xl bg-teal-600 hover:bg-teal-700 text-white text-sm font-bold shadow-sm"
            >
              Send Announcement
            </button>
          </form>

          <div className="lg:col-span-8 space-y-3">
            {notifications.map((n) => (
              <div
                key={n.id}
                className="bg-white rounded-2xl border border-slate-200/90 p-4 shadow-sm space-y-1.5"
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="font-bold text-navy-900 text-sm">{n.title}</span>
                  <span className="px-2.5 py-0.5 rounded-full text-[11px] font-semibold bg-slate-100 text-slate-700">
                    {n.delivery_status}
                  </span>
                </div>
                <p className="text-xs text-slate-600 leading-relaxed">{n.message}</p>
                <div className="text-[11px] text-slate-400">
                  {n.notification_type} • {new Date(n.sent_at).toLocaleString()}
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Routes Tab */}
      {tab === 'routes' && (
        <div className="bg-white rounded-2xl border border-slate-200/90 p-6 shadow-sm space-y-3.5">
          <h2 className="font-display text-base font-bold text-navy-900">Configured Corridors</h2>
          {routes.map((r) => (
            <div
              key={r.id}
              className="p-4 rounded-xl border border-slate-200 flex flex-wrap items-center justify-between gap-3"
            >
              <div>
                <div className="font-bold text-navy-900 text-sm">
                  {r.route_code} — {r.route_name}
                </div>
                <div className="text-xs text-slate-500 mt-0.5">
                  {(r.total_distance / 1000).toFixed(2)} km • {r.stops.length} stops • Buses:{' '}
                  {r.assigned_buses.join(', ') || 'None'}
                </div>
              </div>
              <DataSourceBadge
                sourceType={r.source_type}
                simulationFlag={true}
                labelOverride="OSRM VERIFIED"
              />
            </div>
          ))}
        </div>
      )}

      {/* Analytics Tab */}
      {tab === 'analytics' && (
        <div className="bg-white rounded-2xl border border-slate-200/90 p-6 shadow-sm overflow-x-auto">
          <h2 className="font-display text-base font-bold text-navy-900 mb-4">
            Route Performance Summary
          </h2>
          <table className="w-full text-sm text-left">
            <thead>
              <tr className="border-b border-slate-200 text-xs uppercase text-slate-500">
                <th className="py-3 pr-4">Route</th>
                <th className="py-3 pr-4">Distance</th>
                <th className="py-3 pr-4">Baseline Duration</th>
                <th className="py-3 pr-4">Buses</th>
                <th className="py-3 pr-4">Avg Speed</th>
                <th className="py-3">Avg Delay</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 tabular-nums">
              {routeAnalytics.map((ra) => (
                <tr key={ra.route_id} className="hover:bg-slate-50/80">
                  <td className="py-3 pr-4 font-bold text-navy-900">{ra.route_code}</td>
                  <td className="py-3 pr-4">{(ra.total_distance_m / 1000).toFixed(2)} km</td>
                  <td className="py-3 pr-4">{Math.round(ra.estimated_duration_s / 60)} min</td>
                  <td className="py-3 pr-4">{ra.assigned_bus_count}</td>
                  <td className="py-3 pr-4">{ra.average_speed_kmh} km/h</td>
                  <td className="py-3">{ra.average_delay_seconds}s</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {/* Data Sources Provenance Tab */}
      {tab === 'sources' && dataSources && (
        <div className="bg-white rounded-2xl border border-slate-200/90 p-6 shadow-sm space-y-5">
          <h2 className="font-display text-base font-bold text-navy-900">
            Data Source Provenance & Integration Audit
          </h2>
          <p className="text-sm text-slate-600">{dataSources.provenance_policy}</p>
          <div className="grid sm:grid-cols-2 gap-4 text-sm">
            <div className="p-4 rounded-xl bg-slate-50 border border-slate-200">
              <div className="font-bold text-navy-900">Map Attribution</div>
              <div className="text-xs text-slate-600 mt-1">{dataSources.map_attribution}</div>
            </div>
            <div className="p-4 rounded-xl bg-slate-50 border border-slate-200">
              <div className="font-bold text-navy-900">External Traffic Providers</div>
              <div className="text-xs text-slate-600 mt-1">
                Active: {dataSources.external_traffic.active_mode} | TomTom:{' '}
                {dataSources.external_traffic.tomtom_configured ? 'Configured' : 'Fallback'} | HERE:{' '}
                {dataSources.external_traffic.here_configured ? 'Configured' : 'Fallback'}
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
