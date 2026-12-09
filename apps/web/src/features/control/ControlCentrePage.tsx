import React, { useCallback, useEffect, useRef, useState } from 'react';
import {
  Activity,
  BatteryCharging,
  Bell,
  Bus,
  CheckCircle2,
  Cpu,
  Radio,
  ShieldAlert,
  TrafficCone,
  Zap,
} from 'lucide-react';
import { api } from '../../services/api';
import { useAuth } from '../../stores/authStore';
import { useLiveWs } from '../../hooks/useLiveWs';
import { PageHeader } from '../../components/PageHeader';
import { DataSourceBadge } from '../../components/DataSourceBadge';
import { WsEnvelope } from '../../types';

export const ControlCentrePage: React.FC = () => {
  const { user, login } = useAuth();
  const [overview, setOverview] = useState<any>(null);
  const [events, setEvents] = useState<any[]>([]);
  const [adasEvents, setAdasEvents] = useState<any[]>([]);
  const [junctions, setJunctions] = useState<any[]>([]);
  const [v2iRequests, setV2IRequests] = useState<any[]>([]);
  const [batteries, setBatteries] = useState<any[]>([]);
  const [zones, setZones] = useState<any[]>([]);
  const [sessions, setSessions] = useState<any[]>([]);
  const [subTab, setSubTab] = useState<'events' | 'adas' | 'v2i' | 'ev'>('events');
  const [statusMsg, setStatusMsg] = useState<string | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);

  const canControl = user && (user.role === 'admin' || user.role === 'operator');

  const loadAll = useCallback(async () => {
    try {
      setLoadError(null);
      const [ov, evs, adas, jncs, reqs, bats, zns, sess] = await Promise.all([
        api.getControlCentreOverview(),
        api.getControlCentreEvents(30),
        api.getAdasEvents(),
        api.getV2IJunctions(),
        api.getV2IRequests(),
        api.getEvBatteries(),
        api.getEvZones(),
        api.getEvSessions(),
      ]);
      setOverview(ov);
      setEvents(evs);
      setAdasEvents(adas);
      setJunctions(jncs);
      setV2IRequests(reqs);
      setBatteries(bats);
      setZones(zns);
      setSessions(sess);
    } catch (err: any) {
      setLoadError(
        err?.message ||
          'Unable to load Control Centre API. Make sure the backend server on port 8000 is restarted with the latest code.'
      );
    }
  }, []);

  const refreshTimerRef = useRef<number | null>(null);

  const scheduleRefresh = useCallback(() => {
    if (refreshTimerRef.current) {
      window.clearTimeout(refreshTimerRef.current);
    }
    refreshTimerRef.current = window.setTimeout(() => {
      refreshTimerRef.current = null;
      loadAll();
    }, 1200);
  }, [loadAll]);

  const onWs = useCallback(
    (evt: WsEnvelope) => {
      if (
        evt.event_type.startsWith('adas.') ||
        evt.event_type.startsWith('v2i.') ||
        evt.event_type.startsWith('ev.') ||
        evt.event_type.startsWith('traffic.') ||
        evt.event_type === 'bus.status.changed'
      ) {
        const payload = evt.payload || {};
        const subsystem = evt.event_type.split('.')[0].toUpperCase();
        const synthetic = {
          id: `${evt.event_type}-${evt.timestamp}-${Math.random().toString(36).slice(2, 7)}`,
          subsystem,
          event_type: evt.event_type,
          severity: payload.severity || (evt.event_type.includes('emergency') ? 'CRITICAL' : 'INFO'),
          message:
            payload.message ||
            payload.event_label ||
            `${evt.event_type} ${payload.bus_code ? `(${payload.bus_code})` : ''}`.trim(),
          source_type: payload.source_type || `SIMULATED_${subsystem}`,
          created_at: evt.timestamp,
        };
        setEvents((prev) => [synthetic, ...prev].slice(0, 30));
      }
      scheduleRefresh();
    },
    [scheduleRefresh]
  );
  const { connected } = useLiveWs(onWs, loadAll);

  useEffect(() => {
    loadAll();
  }, [loadAll]);

  useEffect(() => {
    if (connected) return;
    const t = window.setInterval(loadAll, 10000);
    return () => window.clearInterval(t);
  }, [connected, loadAll]);

  useEffect(() => {
    return () => {
      if (refreshTimerRef.current) window.clearTimeout(refreshTimerRef.current);
    };
  }, []);

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-6 space-y-6">
      <PageHeader
        eyebrow="Unified Smart Corridor Operations"
        title="Central Intelligent Transport Control Centre"
        description="Real-time monitoring across Fleet GPS, Traffic, ADAS Safety, V2I Signal Priority, and Opportunity EV Charging simulations."
        rightSlot={
          <div className="flex flex-wrap items-center gap-2.5">
            {!canControl && !import.meta.env.PROD && (
              <button
                type="button"
                onClick={() => login('admin@mysurusmartbus.in', 'Admin@123')}
                className="px-3.5 py-2 rounded-xl bg-teal-600 hover:bg-teal-700 text-white text-xs font-bold shadow-sm"
              >
                Unlock Controls (Admin)
              </button>
            )}
            <span className="inline-flex items-center gap-2 px-3.5 py-2 rounded-xl bg-navy-900 text-teal-300 text-xs font-bold">
              <Radio className="w-3.5 h-3.5 animate-pulse" />
              {connected ? 'Live Control Stream' : 'Polling Sync'}
            </span>
          </div>
        }
      />

      {loadError && (
        <div className="p-3.5 rounded-xl bg-red-50 border border-red-200 text-xs text-red-800 font-medium flex flex-wrap items-center justify-between gap-2">
          <span>
            {loadError} (If you see 404 Not Found, restart the backend server on port 8000 so it loads the new Control Centre routes.)
          </span>
          <button
            type="button"
            onClick={loadAll}
            className="px-3 py-1 rounded-lg bg-red-700 text-white font-bold hover:bg-red-800"
          >
            Retry
          </button>
        </div>
      )}

      {statusMsg && (
        <div className="p-3.5 rounded-xl bg-teal-50 border border-teal-200 text-xs text-teal-900 font-medium flex justify-between">
          <span>{statusMsg}</span>
          <button onClick={() => setStatusMsg(null)} className="underline font-bold">
            Dismiss
          </button>
        </div>
      )}

      {/* 12 Subsystem KPIs */}
      {overview && (
        <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-3.5">
          {[
            { label: 'Active Buses', value: `${overview.active_buses} / ${overview.total_buses}`, icon: Bus },
            { label: 'Delayed / Stale', value: `${overview.delayed_buses} / ${overview.stale_buses}`, icon: Activity },
            { label: 'Traffic Incidents', value: overview.active_traffic_incidents, icon: ShieldAlert },
            { label: 'ADAS Alerts', value: overview.active_adas_alerts, icon: Cpu },
            { label: 'V2I Approved', value: `${overview.v2i_approved} / ${overview.v2i_priority_requests}`, icon: TrafficCone },
            { label: 'Avg Fleet SoC', value: `${overview.avg_battery_pct}%`, icon: BatteryCharging },
          ].map((k) => (
            <div key={k.label} className="bg-white rounded-2xl border border-slate-200/90 p-4 shadow-sm">
              <div className="flex items-center justify-between text-[11px] font-bold uppercase text-slate-500">
                <span>{k.label}</span>
                <k.icon className="w-4 h-4 text-teal-600" />
              </div>
              <div className="font-display text-2xl font-bold text-navy-900 mt-1.5 tabular-nums">
                {k.value}
              </div>
            </div>
          ))}
        </div>
      )}

      {/* Subsystem Tabs */}
      <div className="bg-white rounded-2xl border border-slate-200/90 p-2 flex flex-wrap gap-1.5 shadow-sm">
        {[
          ['events', 'Unified Event Feed', Activity],
          ['adas', 'ADAS Safety', ShieldAlert],
          ['v2i', 'V2I & Signal Priority', TrafficCone],
          ['ev', 'Dynamic EV Charging', Zap],
        ].map(([id, label, Icon]: any) => (
          <button
            key={id}
            type="button"
            onClick={() => setSubTab(id)}
            className={`inline-flex items-center gap-2 px-4 py-2.5 rounded-xl text-xs font-bold transition-colors ${
              subTab === id
                ? 'bg-navy-900 text-white shadow-sm'
                : 'text-slate-600 hover:bg-slate-100 hover:text-navy-900'
            }`}
          >
            <Icon className="w-3.5 h-3.5" />
            {label}
          </button>
        ))}
      </div>

      {/* Unified Event Feed */}
      {subTab === 'events' && (
        <div className="bg-white rounded-2xl border border-slate-200/90 p-6 shadow-sm space-y-4">
          <div className="flex items-center justify-between">
            <h2 className="font-display text-base font-bold text-navy-900">
              Recent Corridor Simulation Events ({events.length})
            </h2>
            <DataSourceBadge sourceType="SIMULATED_GPS" simulationFlag={true} labelOverride="SIMULATION EVENTS" />
          </div>
          {events.length === 0 ? (
            <p className="text-sm text-slate-500 py-4">
              No subsystem events recorded yet. Trigger an ADAS, V2I, EV, or Integrated scenario to populate the feed.
            </p>
          ) : (
            <div className="divide-y divide-slate-100">
              {events.map((e) => (
                <div key={e.event_id} className="py-3 flex flex-wrap items-center justify-between gap-3 text-xs">
                  <div className="space-y-0.5">
                    <div className="font-bold text-navy-900">
                      <span className="text-teal-700">{e.event_type}</span> • {e.entity_type}: {e.entity_id}
                    </div>
                    <div className="text-slate-500 font-mono text-[11px]">
                      {e.scenario_id || 'CONTINUOUS_LOOP'} • {JSON.stringify(e.payload)}
                    </div>
                  </div>
                  <div className="flex items-center gap-2 shrink-0">
                    <DataSourceBadge sourceType={e.source_type} simulationFlag={e.simulation_flag} labelOverride={e.source_type} />
                    <span className="text-slate-400 tabular-nums">
                      {new Date(e.timestamp).toLocaleTimeString()}
                    </span>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      {/* ADAS Safety Tab */}
      {subTab === 'adas' && (
        <div className="space-y-4">
          <div className="bg-white rounded-2xl border border-slate-200/90 p-5 shadow-sm flex flex-wrap items-center justify-between gap-3">
            <div>
              <h2 className="font-display text-base font-bold text-navy-900">
                ADAS Safety Simulation (AEBS, Pedestrian, Blind-Spot, Drowsiness)
              </h2>
              <p className="text-xs text-slate-500">
                Simulated software-level safety warnings — no physical camera/radar sensors attached.
              </p>
            </div>
            {canControl && (
              <div className="flex flex-wrap gap-2">
                {['PEDESTRIAN_DETECTED', 'AEBS_EMERGENCY_BRAKING', 'BLIND_SPOT_OCCUPIED', 'DRIVER_DROWSINESS'].map((evt) => (
                  <button
                    key={evt}
                    type="button"
                    onClick={async () => {
                      await api.triggerAdasScenario('MY-101', evt);
                      setStatusMsg(`Triggered simulated ADAS event ${evt} on MY-101`);
                      loadAll();
                    }}
                    className="px-3 py-1.5 rounded-lg bg-red-600 hover:bg-red-700 text-white text-xs font-bold"
                  >
                    + {evt.replace(/_/g, ' ')}
                  </button>
                ))}
              </div>
            )}
          </div>

          <div className="grid md:grid-cols-2 gap-4">
            {adasEvents.map((a) => (
              <div key={a.id} className="bg-white rounded-2xl border border-slate-200/90 p-5 shadow-sm space-y-2.5">
                <div className="flex items-center justify-between">
                  <span className="font-display font-bold text-navy-900 text-sm">
                    {a.bus_code} • {a.event_type}
                  </span>
                  <span className="px-2.5 py-0.5 rounded-full text-[11px] font-bold bg-red-100 text-red-800">
                    {a.severity}
                  </span>
                </div>
                <p className="text-xs text-slate-600">{a.warning_message}</p>
                <div className="flex items-center justify-between pt-2 border-t border-slate-100 text-xs">
                  <DataSourceBadge sourceType="SIMULATED_GPS" simulationFlag={true} labelOverride="ADAS SIMULATION" />
                  {a.status === 'ACTIVE' && canControl ? (
                    <button
                      type="button"
                      onClick={async () => {
                        await api.resolveAdasEvent(a.id);
                        loadAll();
                      }}
                      className="px-3 py-1 rounded-lg bg-emerald-600 text-white font-bold"
                    >
                      Resolve
                    </button>
                  ) : (
                    <span className="inline-flex items-center gap-1 text-emerald-700 font-semibold">
                      <CheckCircle2 className="w-3.5 h-3.5" /> {a.status}
                    </span>
                  )}
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* V2I & TSP Tab */}
      {subTab === 'v2i' && (
        <div className="space-y-5">
          <div className="bg-white rounded-2xl border border-slate-200/90 p-5 shadow-sm flex flex-wrap items-center justify-between gap-3">
            <div>
              <h2 className="font-display text-base font-bold text-navy-900">
                Mysuru RSU Junctions & Transit Signal Priority (TSP)
              </h2>
              <p className="text-xs text-slate-500">
                Software-level V2I simulation; actual signal control requires authorized roadside controllers.
              </p>
            </div>
            {canControl && (
              <button
                type="button"
                onClick={async () => {
                  const res = await api.triggerV2IScenario('MY-102', 'JNC-01');
                  setStatusMsg(`V2I TSP Request: ${res.bus_code} @ ${res.junction_code} -> ${res.status}`);
                  loadAll();
                }}
                className="px-4 py-2 rounded-xl bg-teal-600 hover:bg-teal-700 text-white text-xs font-bold"
              >
                Simulate TSP Request (MY-102 @ K.R. Circle)
              </button>
            )}
          </div>

          <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-4">
            {junctions.map((j) => (
              <div key={j.id} className="bg-white rounded-2xl border border-slate-200/90 p-4 shadow-sm space-y-2">
                <div className="flex items-center justify-between">
                  <span className="font-display font-bold text-navy-900 text-sm">{j.junction_code}</span>
                  <DataSourceBadge sourceType="SIMULATED_GPS" simulationFlag={true} labelOverride="V2I SIMULATION" />
                </div>
                <div className="text-xs font-semibold text-slate-800">{j.name}</div>
                <div className="text-[11px] text-slate-500">RSU: {j.rsu_id}</div>
                <div className="pt-2 border-t border-slate-100 flex items-center justify-between text-xs">
                  <span>Signal Phase:</span>
                  <span className={`font-bold ${j.priority_active ? 'text-teal-700' : 'text-navy-900'}`}>
                    {j.signal_phase}
                  </span>
                </div>
              </div>
            ))}
          </div>

          <div className="bg-white rounded-2xl border border-slate-200/90 p-5 shadow-sm overflow-x-auto">
            <h3 className="font-display text-sm font-bold text-navy-900 mb-3">Priority Requests</h3>
            <table className="w-full text-xs text-left">
              <thead>
                <tr className="border-b border-slate-200 text-slate-500 uppercase">
                  <th className="py-2 pr-3">Bus</th>
                  <th className="py-2 pr-3">Junction</th>
                  <th className="py-2 pr-3">Status</th>
                  <th className="py-2 pr-3">ETA Gain</th>
                  <th className="py-2">Reason</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {v2iRequests.map((r) => (
                  <tr key={r.id}>
                    <td className="py-2.5 pr-3 font-bold text-navy-900">{r.bus_code}</td>
                    <td className="py-2.5 pr-3">{r.junction_name || r.junction_code}</td>
                    <td className="py-2.5 pr-3 font-bold text-teal-700">{r.status}</td>
                    <td className="py-2.5 pr-3">-{r.eta_gain_seconds}s</td>
                    <td className="py-2.5 text-slate-600">{r.reason}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* EV Charging Tab */}
      {subTab === 'ev' && (
        <div className="space-y-5">
          <div className="bg-white rounded-2xl border border-slate-200/90 p-5 shadow-sm flex flex-wrap items-center justify-between gap-3">
            <div>
              <h2 className="font-display text-base font-bold text-navy-900">
                Dynamic &amp; Opportunity EV Charging Simulation
              </h2>
              <p className="text-xs text-slate-500">
                Proposed future physical subsystem — simulated battery SoC and charging zones on Mysuru corridors.
              </p>
            </div>
            {canControl && (
              <button
                type="button"
                onClick={async () => {
                  const res = await api.triggerEvScenario('MY-103', 'CZ-CBS-01');
                  setStatusMsg(`EV Charging Simulated: ${res.bus_code} @ ${res.zone_code} -> ${res.battery_pct}%`);
                  loadAll();
                }}
                className="px-4 py-2 rounded-xl bg-teal-600 hover:bg-teal-700 text-white text-xs font-bold"
              >
                Simulate Opportunity Charge (MY-103)
              </button>
            )}
          </div>

          <div className="grid sm:grid-cols-2 lg:grid-cols-5 gap-4">
            {batteries.map((b) => (
              <div key={b.bus_code} className="bg-white rounded-2xl border border-slate-200/90 p-4 shadow-sm space-y-2">
                <div className="flex items-center justify-between">
                  <span className="font-display font-bold text-navy-900">{b.bus_code}</span>
                  <span className="text-xs font-bold text-teal-700">{b.battery_pct}%</span>
                </div>
                <div className="h-2.5 bg-slate-100 rounded-full overflow-hidden">
                  <div
                    className={`h-full rounded-full ${b.battery_pct < 25 ? 'bg-red-500' : 'bg-teal-600'}`}
                    style={{ width: `${Math.min(100, b.battery_pct)}%` }}
                  />
                </div>
                <div className="text-xs text-slate-600 flex justify-between">
                  <span>{b.charging_state}</span>
                  <span>{b.estimated_range_km} km</span>
                </div>
              </div>
            ))}
          </div>

          <div className="grid md:grid-cols-2 gap-5">
            <div className="bg-white rounded-2xl border border-slate-200/90 p-5 shadow-sm space-y-3">
              <h3 className="font-display text-sm font-bold text-navy-900">Configured Charging Zones</h3>
              {zones.map((z) => (
                <div key={z.id} className="p-3 rounded-xl bg-slate-50 border border-slate-100 text-xs flex justify-between items-center">
                  <div>
                    <div className="font-bold text-navy-900">{z.zone_code} — {z.name}</div>
                    <div className="text-slate-500">{z.charging_type} • {z.power_kw} kW</div>
                  </div>
                  <DataSourceBadge sourceType="SIMULATED_EV" simulationFlag={true} labelOverride="EV SIMULATION" />
                </div>
              ))}
            </div>

            <div className="bg-white rounded-2xl border border-slate-200/90 p-5 shadow-sm space-y-3">
              <h3 className="font-display text-sm font-bold text-navy-900">Charging Sessions</h3>
              {sessions.length === 0 ? (
                <p className="text-xs text-slate-500">No charging sessions recorded yet.</p>
              ) : (
                sessions.slice(0, 6).map((s) => (
                  <div key={s.id} className="p-3 rounded-xl bg-slate-50 border border-slate-100 text-xs flex justify-between">
                    <div>
                      <span className="font-bold text-navy-900">{s.bus_code}</span> @ {s.zone_code}
                    </div>
                    <div className="font-semibold text-teal-700">
                      +{s.energy_delivered_kwh} kWh ({s.current_battery_pct}%)
                    </div>
                  </div>
                ))
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
