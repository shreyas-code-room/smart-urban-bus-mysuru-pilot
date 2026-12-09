import React, { useCallback, useEffect, useState } from 'react';
import {
  Activity,
  AlertOctagon,
  AlertTriangle,
  Ban,
  BatteryCharging,
  Bus,
  CheckCircle2,
  Clock,
  Cpu,
  KeyRound,
  Layers,
  Play,
  Radio,
  Server,
  TrafficCone,
  Wifi,
  WifiOff,
} from 'lucide-react';
import { api } from '../../services/api';
import { useAuth } from '../../stores/authStore';
import { useLiveWs } from '../../hooks/useLiveWs';
import { MysuruMap } from '../../components/MysuruMap';
import { PageHeader } from '../../components/PageHeader';
import { DataSourceBadge } from '../../components/DataSourceBadge';
import {
  BusStop,
  GpsTelemetryActivity,
  LiveBus,
  NotificationItem,
  RouteItem,
  SimulationState,
  TrafficEvent,
  WsEnvelope,
} from '../../types';

const SCENARIOS = [
  {
    id: 'SCENARIO_1_NORMAL',
    title: '1. Normal Movement',
    desc: 'Resets fleet on Mysuru corridors with 15s GPS updates & normal traffic.',
    icon: Play,
    color: 'bg-teal-600',
  },
  {
    id: 'SCENARIO_2_CONGESTION',
    title: '2. Heavy Congestion',
    desc: 'Slows MY-102 on MY-R02, raises ETA (+delay), and alerts passengers.',
    icon: AlertTriangle,
    color: 'bg-amber-600',
  },
  {
    id: 'SCENARIO_3_BLOCKAGE',
    title: '3. Road Blockage',
    desc: 'Blocks road segment, halts MY-102, and sends diversion alert.',
    icon: Ban,
    color: 'bg-red-700',
  },
  {
    id: 'SCENARIO_4_RECOVERY',
    title: '4. Traffic Recovery',
    desc: 'Clears incidents, restores speed, and sends recovery ETA alert.',
    icon: CheckCircle2,
    color: 'bg-emerald-600',
  },
  {
    id: 'SCENARIO_5_GPS_STALE',
    title: '5. GPS Disconnection',
    desc: 'Stops telemetry for MY-102; freshness check marks STALE after 45s.',
    icon: WifiOff,
    color: 'bg-slate-700',
  },
  {
    id: 'SCENARIO_6_ADAS_SAFETY',
    title: '6. ADAS Safety Alert',
    desc: 'Simulates pedestrian detection on MY-101 & logs to Control Centre.',
    icon: Cpu,
    color: 'bg-rose-700',
  },
  {
    id: 'SCENARIO_7_V2I_PRIORITY',
    title: '7. V2I Signal Priority',
    desc: 'MY-102 requests TSP at Mysuru junction; signal phase switches.',
    icon: TrafficCone,
    color: 'bg-indigo-600',
  },
  {
    id: 'SCENARIO_8_EV_CHARGING',
    title: '8. EV Charging Zone',
    desc: 'MY-103 enters opportunity charging zone & increases battery SoC.',
    icon: BatteryCharging,
    color: 'bg-teal-700',
  },
  {
    id: 'SCENARIO_9_INTEGRATED_SMART_CORRIDOR',
    title: '9. Integrated Corridor',
    desc: 'Flagship demo: runs GPS + Congestion + ADAS + V2I + EV + Alerts.',
    icon: Layers,
    color: 'bg-navy-900',
  },
] as const;

export const TrafficDemoPage: React.FC = () => {
  const { user, login } = useAuth();
  const [buses, setBuses] = useState<LiveBus[]>([]);
  const [routes, setRoutes] = useState<RouteItem[]>([]);
  const [stops, setStops] = useState<BusStop[]>([]);
  const [events, setEvents] = useState<TrafficEvent[]>([]);
  const [notifications, setNotifications] = useState<NotificationItem[]>([]);
  const [simState, setSimState] = useState<SimulationState | null>(null);
  const [telemetryRows, setTelemetryRows] = useState<GpsTelemetryActivity[]>([]);
  const [providerStatus, setProviderStatus] = useState<any>(null);
  const [activeScenario, setActiveScenario] = useState<string>('SCENARIO_1_NORMAL');
  const [statusMsg, setStatusMsg] = useState<string | null>(null);
  const [nowMs, setNowMs] = useState<number>(Date.now());

  const loadSnapshot = useCallback(async () => {
    const [b, r, s, ev, n, prov, sim, tel] = await Promise.all([
      api.getBuses(),
      api.getRoutes(),
      api.getStops(),
      api.getTrafficEvents(false),
      api.getNotifications(),
      api.getTrafficProviderStatus(),
      api.getSimulationStatus(),
      api.getRecentTelemetry(25),
    ]);
    setBuses(b);
    setRoutes(r);
    setStops(s);
    setEvents(ev);
    setNotifications(n.slice(0, 8));
    setProviderStatus(prov);
    setSimState(sim);
    setTelemetryRows(tel.slice(0, 25));
  }, []);

  useEffect(() => {
    loadSnapshot().catch(() => {});
    const poll = window.setInterval(() => {
      api.getBuses().then(setBuses).catch(() => {});
      api.getSimulationStatus().then(setSimState).catch(() => {});
    }, 5000);
    const clock = window.setInterval(() => setNowMs(Date.now()), 1000);
    return () => {
      window.clearInterval(poll);
      window.clearInterval(clock);
    };
  }, [loadSnapshot]);

  const onWs = useCallback(
    (evt: WsEnvelope) => {
      if (evt.event_type === 'bus.location.updated') {
        const updated = evt.payload as LiveBus;
        setBuses((prev) => prev.map((b) => (b.bus_code === updated.bus_code ? updated : b)));
        if (updated.latitude != null && updated.longitude != null) {
          const entry: GpsTelemetryActivity = {
            id: evt.event_id,
            timestamp: updated.last_updated_at || evt.timestamp,
            bus_code: updated.bus_code,
            route_code: updated.route_code || 'UNASSIGNED',
            latitude: updated.latitude,
            longitude: updated.longitude,
            speed_kmh: updated.current_speed,
            heading: updated.heading,
            source_type: evt.source?.source_type || updated.data_source,
            simulation_flag: evt.source?.simulation_flag ?? updated.simulation_flag,
            processing_status: 'PROCESSED',
          };
          setTelemetryRows((prev) => [entry, ...prev].slice(0, 25));
        }
        api.getSimulationStatus().then(setSimState).catch(() => {});
      } else if (
        evt.event_type.startsWith('traffic.event') ||
        evt.event_type === 'notification.created' ||
        evt.event_type === 'bus.status.changed' ||
        evt.event_type.startsWith('simulation.')
      ) {
        loadSnapshot().catch(() => {});
      }
    },
    [loadSnapshot]
  );

  const { connected } = useLiveWs(onWs, loadSnapshot);
  const canTrigger = user && (user.role === 'admin' || user.role === 'operator');

  const triggerScenario = async (scenario_id: (typeof SCENARIOS)[number]['id']) => {
    try {
      setActiveScenario(scenario_id);
      const res = await api.triggerDemoScenario({ scenario_id, bus_code: 'MY-102' });
      setStatusMsg(`${scenario_id} active — ${JSON.stringify(res)}`);
      await loadSnapshot();
    } catch (err: any) {
      setStatusMsg(`Error: ${err.message}`);
    }
  };

  const handleSyncExternal = async () => {
    try {
      const res = await api.syncExternalTraffic();
      if (res.synced) {
        setStatusMsg(
          `Synced live Mysuru traffic from ${res.provider.toUpperCase()}: ${res.flow_samples.length} corridor samples, ${res.events_created} congestion events.`
        );
      } else {
        setStatusMsg(res.reason || 'External traffic provider not configured.');
      }
      await loadSnapshot();
    } catch (err: any) {
      setStatusMsg(`External sync error: ${err.message}`);
    }
  };

  const intervalSec = simState?.gps_update_interval_seconds ?? 15;
  const nextUpdateSec = simState?.next_expected_update_at
    ? Math.max(0, Math.round((new Date(simState.next_expected_update_at).getTime() - nowMs) / 1000))
    : null;

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-6 space-y-6">
      <PageHeader
        eyebrow="Conference Demonstration & Telemetry Monitor"
        title="Mysuru Pilot Conference Demo"
        description="Automated 15-second GPS simulation across verified Mysuru corridors with live ETA recalculation, traffic scenarios, and event-driven passenger alerts."
        rightSlot={
          <div className="flex flex-wrap items-center gap-2.5">
            {providerStatus && !providerStatus.fallback_mode ? (
              <button
                type="button"
                onClick={handleSyncExternal}
                className="px-3.5 py-2 rounded-xl bg-white hover:bg-slate-50 border border-slate-200 text-xs font-bold text-navy-900 shadow-sm transition-colors"
              >
                {`Sync ${providerStatus.active_provider.toUpperCase()} Live Traffic`}
              </button>
            ) : (
              <DataSourceBadge
                sourceType="SIMULATED_GPS"
                simulationFlag={true}
                labelOverride="SIMULATED DEMO DATA ONLY"
              />
            )}
            <span
              className={`inline-flex items-center gap-2 px-3.5 py-2 rounded-xl text-xs font-bold shadow-sm border ${
                connected
                  ? 'bg-navy-900 text-teal-300 border-navy-800'
                  : 'bg-amber-50 text-amber-800 border-amber-200'
              }`}
            >
              {connected ? <Wifi className="w-3.5 h-3.5" /> : <WifiOff className="w-3.5 h-3.5" />}
              {connected ? 'WebSocket Connected' : 'Polling Sync'}
            </span>
          </div>
        }
      />

      {/* 1. Simulation Monitor Panel */}
      <section className="bg-white rounded-2xl border border-slate-200/90 p-5 shadow-sm space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 pb-3">
          <div className="flex items-center gap-2">
            <Server className="w-4 h-4 text-teal-600" />
            <h2 className="font-display text-sm font-bold uppercase tracking-wider text-navy-900">
              Simulation Monitor
            </h2>
          </div>
          <span className="text-xs text-slate-500">
            Active Scenario:{' '}
            <strong className="text-navy-900">{simState?.active_scenario || activeScenario}</strong>
          </span>
        </div>

        <div className="grid grid-cols-2 sm:grid-cols-4 lg:grid-cols-8 gap-3">
          <div className="bg-slate-50 rounded-xl p-3 border border-slate-100">
            <div className="text-[10px] font-bold uppercase text-slate-500">Sim Status</div>
            <div className="font-display font-bold text-sm text-teal-700 mt-1">
              {simState?.status || 'RUNNING'}
            </div>
          </div>
          <div className="bg-slate-50 rounded-xl p-3 border border-slate-100">
            <div className="text-[10px] font-bold uppercase text-slate-500">GPS Interval</div>
            <div className="font-display font-bold text-sm text-navy-900 mt-1 tabular-nums">
              {intervalSec}s ({simState?.speed_multiplier ?? 1}x)
            </div>
          </div>
          <div className="bg-slate-50 rounded-xl p-3 border border-slate-100">
            <div className="text-[10px] font-bold uppercase text-slate-500">Last Update</div>
            <div className="font-semibold text-xs text-navy-900 mt-1 tabular-nums">
              {simState?.last_update_at
                ? new Date(simState.last_update_at).toLocaleTimeString()
                : 'Pending tick'}
            </div>
          </div>
          <div className="bg-slate-50 rounded-xl p-3 border border-slate-100">
            <div className="text-[10px] font-bold uppercase text-slate-500">Next Expected</div>
            <div className="font-semibold text-xs text-navy-900 mt-1 tabular-nums">
              {nextUpdateSec != null ? `in ${nextUpdateSec}s` : `~${intervalSec}s`}
            </div>
          </div>
          <div className="bg-slate-50 rounded-xl p-3 border border-slate-100">
            <div className="text-[10px] font-bold uppercase text-slate-500">Active Buses</div>
            <div className="font-display font-bold text-sm text-navy-900 mt-1 tabular-nums">
              {simState?.active_simulated_buses ?? buses.filter((b) => !b.is_stale).length} /{' '}
              {buses.length || 5}
            </div>
          </div>
          <div className="bg-slate-50 rounded-xl p-3 border border-slate-100">
            <div className="text-[10px] font-bold uppercase text-slate-500">WebSocket</div>
            <div className="font-semibold text-xs text-navy-900 mt-1">
              {connected ? 'Connected' : 'Reconnecting'}
            </div>
          </div>
          <div className="bg-slate-50 rounded-xl p-3 border border-slate-100">
            <div className="text-[10px] font-bold uppercase text-slate-500">Traffic Feed</div>
            <div className="font-semibold text-xs text-navy-900 mt-1 uppercase">
              {simState?.traffic_provider || providerStatus?.active_provider || 'simulation'}
            </div>
          </div>
          <div className="bg-amber-50 rounded-xl p-3 border border-amber-200/70">
            <div className="text-[10px] font-bold uppercase text-amber-800">Data Source</div>
            <div className="font-bold text-[11px] text-amber-900 mt-1 truncate">
              {simState?.data_source_label || 'SIMULATED_GPS'}
            </div>
          </div>
        </div>
      </section>

      {!canTrigger && !import.meta.env.PROD && (
        <div className="p-4 rounded-2xl bg-amber-50 border border-amber-200 text-sm text-amber-950 flex flex-wrap items-center justify-between gap-3">
          <span>Unlock one-click scenario controls using the pilot operator account.</span>
          <button
            type="button"
            onClick={() => login('admin@mysurusmartbus.in', 'Admin@123')}
            className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-navy-900 hover:bg-navy-800 text-white text-xs font-bold shadow-sm"
          >
            <KeyRound className="w-3.5 h-3.5" />
            Unlock Demo Controls (Admin)
          </button>
        </div>
      )}

      {statusMsg && (
        <div className="p-3.5 rounded-xl bg-teal-50 border border-teal-200 text-xs text-teal-900 font-mono break-all">
          {statusMsg}
        </div>
      )}

      {/* 2. Live Map + Active Bus & Route Details */}
      <div className="grid lg:grid-cols-12 gap-6 items-start">
        <div className="lg:col-span-8 space-y-5">
          <MysuruMap
            routes={routes}
            stops={stops}
            buses={buses}
            trafficEvents={events.filter((e) => !e.ended_at)}
            heightClass="h-[460px]"
          />

          {/* 3. Active Bus & Route Details */}
          <div className="bg-white rounded-2xl border border-slate-200/90 p-5 shadow-sm space-y-3">
            <div className="flex items-center justify-between">
              <h2 className="font-display text-sm font-bold uppercase tracking-wider text-navy-900 flex items-center gap-2">
                <Bus className="w-4 h-4 text-teal-600" />
                Active Simulated Fleet ({buses.length})
              </h2>
              <span className="text-[11px] text-slate-500">
                Virtual Demo IDs — Not Official KSRTC Fleet
              </span>
            </div>
            <div className="grid sm:grid-cols-2 xl:grid-cols-3 gap-3">
              {buses.map((b) => (
                <div
                  key={b.bus_code}
                  className="p-3 rounded-xl border border-slate-200 bg-slate-50 space-y-1 text-xs"
                >
                  <div className="flex items-center justify-between">
                    <span className="font-display font-bold text-navy-900">{b.bus_code}</span>
                    <span
                      className={`px-2 py-0.5 rounded-full text-[10px] font-bold ${
                        b.is_stale
                          ? 'bg-slate-200 text-slate-700'
                          : b.traffic_status === 'NORMAL'
                          ? 'bg-emerald-100 text-emerald-700'
                          : 'bg-red-100 text-red-700'
                      }`}
                    >
                      {b.is_stale ? 'STALE' : b.traffic_status}
                    </span>
                  </div>
                  <div className="text-slate-600 truncate">
                    {b.route_code} → {b.next_stop_name || 'En route'}
                  </div>
                  <div className="flex justify-between font-semibold text-slate-700 tabular-nums pt-1">
                    <span>{b.current_speed.toFixed(1)} km/h</span>
                    <span className="text-teal-700">
                      {b.eta_seconds != null
                        ? `ETA ${Math.max(1, Math.round(b.eta_seconds / 60))}m`
                        : '--'}
                    </span>
                  </div>
                </div>
              ))}
            </div>
          </div>
        </div>

        {/* 4 & 5. Traffic Incident Panel + Passenger Notification Panel */}
        <div className="lg:col-span-4 space-y-5">
          <div className="bg-white rounded-2xl border border-slate-200/90 p-5 shadow-sm space-y-3">
            <h2 className="font-display font-bold text-sm text-navy-900 flex items-center gap-2">
              <AlertOctagon className="w-4 h-4 text-red-600" />
              Traffic Incidents ({events.filter((e) => !e.ended_at).length} Active)
            </h2>
            {events.length === 0 ? (
              <p className="text-xs text-slate-500">All Mysuru pilot corridors flowing normally.</p>
            ) : (
              <div className="space-y-2.5 max-h-56 overflow-y-auto pr-1">
                {events.slice(0, 5).map((ev) => (
                  <div
                    key={ev.id}
                    className="p-3 rounded-xl border border-slate-200 bg-slate-50 space-y-1.5"
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-bold text-navy-900 text-xs">{ev.event_type}</span>
                      <span className="px-2 py-0.5 rounded-full text-[10px] font-bold bg-red-100 text-red-700">
                        {ev.ended_at ? 'RESOLVED' : ev.severity}
                      </span>
                    </div>
                    <div className="text-[11px] text-slate-600">
                      {ev.road_name || ev.affected_segment_id} • Buses:{' '}
                      {ev.affected_buses.join(', ') || 'None'}
                    </div>
                    <DataSourceBadge sourceType={ev.source_type} simulationFlag={ev.simulation_flag} />
                  </div>
                ))}
              </div>
            )}
          </div>

          <div className="bg-white rounded-2xl border border-slate-200/90 p-5 shadow-sm space-y-3">
            <div className="flex items-center justify-between">
              <h2 className="font-display font-bold text-sm text-navy-900 flex items-center gap-2">
                <Activity className="w-4 h-4 text-teal-600" />
                Event-Driven Passenger Alerts
              </h2>
              <span className="text-[10px] font-semibold text-slate-400">Cooldown Protected</span>
            </div>
            {notifications.length === 0 ? (
              <p className="text-xs text-slate-500">
                No alerts yet. Trigger Congestion or Blockage below to generate event-driven alerts.
              </p>
            ) : (
              <div className="space-y-2.5 max-h-64 overflow-y-auto pr-1">
                {notifications.map((n) => (
                  <div
                    key={n.id}
                    className="p-3 rounded-xl bg-slate-50 border border-slate-100 text-xs space-y-1"
                  >
                    <div className="font-bold text-navy-900">{n.title}</div>
                    <div className="text-slate-600 leading-relaxed">{n.message}</div>
                    <div className="text-[10px] text-slate-400">
                      {new Date(n.sent_at).toLocaleTimeString()} • {n.delivery_status}
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      </div>

      {/* 6. Existing 5 Scenario Buttons */}
      <section className="space-y-3">
        <div className="text-xs font-bold uppercase tracking-wider text-slate-500">
          Repeatable Conference Scenarios
        </div>
        <div className="grid sm:grid-cols-2 lg:grid-cols-5 gap-3.5">
          {SCENARIOS.map((sc) => {
            const isCurrent = activeScenario === sc.id;
            return (
              <button
                key={sc.id}
                type="button"
                disabled={!canTrigger}
                onClick={() => triggerScenario(sc.id)}
                className={`text-left bg-white rounded-2xl border p-4 shadow-sm transition-all disabled:opacity-60 flex flex-col justify-between gap-3 ${
                  isCurrent
                    ? 'border-teal-500 ring-2 ring-teal-500/20 shadow-md'
                    : 'border-slate-200/90 hover:border-teal-400'
                }`}
              >
                <div className="space-y-2">
                  <div
                    className={`w-8 h-8 rounded-lg ${sc.color} text-white flex items-center justify-center`}
                  >
                    <sc.icon className="w-4 h-4" />
                  </div>
                  <div className="font-display font-bold text-sm text-navy-900">{sc.title}</div>
                  <p className="text-xs text-slate-600 leading-relaxed">{sc.desc}</p>
                </div>
                <span className="text-[11px] font-bold text-teal-700">
                  {canTrigger ? 'Run Scenario →' : 'Unlock Above'}
                </span>
              </button>
            );
          })}
        </div>
      </section>

      {/* 7. Recent GPS Telemetry Activity Table (Last 25 Backend Events) */}
      <section className="bg-white rounded-2xl border border-slate-200/90 p-5 shadow-sm space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 pb-3">
          <div className="flex items-center gap-2">
            <Clock className="w-4 h-4 text-teal-600" />
            <h2 className="font-display text-sm font-bold uppercase tracking-wider text-navy-900">
              Recent GPS Telemetry Activity (Latest {telemetryRows.length} / 25)
            </h2>
          </div>
          <span className="text-xs text-slate-500">
            Populated directly from backend telemetry ingestion &amp; WebSocket broadcasts
          </span>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-xs text-left">
            <thead>
              <tr className="border-b border-slate-200 text-[11px] uppercase tracking-wider text-slate-500">
                <th className="py-2.5 pr-4">Timestamp</th>
                <th className="py-2.5 pr-4">Bus Code</th>
                <th className="py-2.5 pr-4">Route</th>
                <th className="py-2.5 pr-4">Latitude, Longitude</th>
                <th className="py-2.5 pr-4">Speed</th>
                <th className="py-2.5 pr-4">Source Type</th>
                <th className="py-2.5">Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 tabular-nums">
              {telemetryRows.length === 0 ? (
                <tr>
                  <td colSpan={7} className="py-6 text-center text-slate-500">
                    Waiting for next 15-second GPS simulation tick...
                  </td>
                </tr>
              ) : (
                telemetryRows.map((row) => (
                  <tr key={row.id} className="hover:bg-slate-50/80">
                    <td className="py-2.5 pr-4 text-slate-600">
                      {new Date(row.timestamp).toLocaleTimeString()}
                    </td>
                    <td className="py-2.5 pr-4 font-bold text-navy-900">{row.bus_code}</td>
                    <td className="py-2.5 pr-4 text-slate-700">{row.route_code}</td>
                    <td className="py-2.5 pr-4 font-mono text-slate-700">
                      {row.latitude.toFixed(5)}, {row.longitude.toFixed(5)}
                    </td>
                    <td className="py-2.5 pr-4 font-semibold">{row.speed_kmh.toFixed(1)} km/h</td>
                    <td className="py-2.5 pr-4">
                      <DataSourceBadge
                        sourceType={row.source_type}
                        simulationFlag={row.simulation_flag}
                      />
                    </td>
                    <td className="py-2.5">
                      <span className="px-2 py-0.5 rounded-full bg-emerald-50 text-emerald-700 border border-emerald-200 font-semibold">
                        {row.processing_status}
                      </span>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </section>
    </div>
  );
};
