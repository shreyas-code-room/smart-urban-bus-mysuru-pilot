import React, { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  Activity,
  AlertTriangle,
  Ban,
  CheckCircle2,
  Play,
  Radio,
  WifiOff,
} from 'lucide-react';
import { api } from '../../services/api';
import { useAuth } from '../../stores/authStore';
import { useLiveWs } from '../../hooks/useLiveWs';
import { MysuruMap } from '../../components/MysuruMap';
import { PageHeader } from '../../components/PageHeader';
import { BusStop, LiveBus, NotificationItem, RouteItem, TrafficEvent, WsEnvelope } from '../../types';

const SCENARIOS = [
  {
    id: 'SCENARIO_1_NORMAL',
    title: '1. Normal Bus Movement',
    desc: 'Resets fleet along Mysuru OSRM corridors with normal traffic speed and live ETAs.',
    icon: Play,
    color: 'bg-teal-600',
  },
  {
    id: 'SCENARIO_2_CONGESTION',
    title: '2. Traffic Congestion',
    desc: 'Applies heavy traffic on MY-R02, slows MY-102, recalculates ETA, and sends delay alert.',
    icon: AlertTriangle,
    color: 'bg-amber-600',
  },
  {
    id: 'SCENARIO_3_BLOCKAGE',
    title: '3. Road Blockage',
    desc: 'Marks corridor segment BLOCKED, halts bus progression, and emits diversion alert.',
    icon: Ban,
    color: 'bg-red-700',
  },
  {
    id: 'SCENARIO_4_RECOVERY',
    title: '4. Traffic Recovery',
    desc: 'Resolves active incidents, restores segment speeds, and dispatches updated arrival alert.',
    icon: CheckCircle2,
    color: 'bg-emerald-600',
  },
  {
    id: 'SCENARIO_5_GPS_STALE',
    title: '5. GPS Disconnection',
    desc: 'Pauses telemetry for MY-102 so freshness detection marks it STALE with last timestamp.',
    icon: WifiOff,
    color: 'bg-slate-700',
  },
] as const;

export const ConferenceDemoPage: React.FC = () => {
  const { user } = useAuth();
  const [buses, setBuses] = useState<LiveBus[]>([]);
  const [routes, setRoutes] = useState<RouteItem[]>([]);
  const [stops, setStops] = useState<BusStop[]>([]);
  const [events, setEvents] = useState<TrafficEvent[]>([]);
  const [notifications, setNotifications] = useState<NotificationItem[]>([]);
  const [wsLog, setWsLog] = useState<WsEnvelope[]>([]);
  const [activeScenario, setActiveScenario] = useState<string>('SCENARIO_1_NORMAL');
  const [statusMsg, setStatusMsg] = useState<string | null>(null);

  const loadSnapshot = useCallback(async () => {
    const [b, r, s, ev, n] = await Promise.all([
      api.getBuses(),
      api.getRoutes(),
      api.getStops(),
      api.getTrafficEvents(true),
      api.getNotifications(),
    ]);
    setBuses(b);
    setRoutes(r);
    setStops(s);
    setEvents(ev);
    setNotifications(n.slice(0, 6));
  }, []);

  useEffect(() => {
    loadSnapshot().catch(() => {});
  }, [loadSnapshot]);

  const onWs = useCallback(
    (evt: WsEnvelope) => {
      setWsLog((prev) => [evt, ...prev].slice(0, 12));
      if (evt.event_type === 'bus.location.updated') {
        const updated = evt.payload as LiveBus;
        setBuses((prev) => prev.map((b) => (b.bus_code === updated.bus_code ? updated : b)));
      } else if (
        evt.event_type.startsWith('traffic.event') ||
        evt.event_type === 'notification.created' ||
        evt.event_type === 'bus.status.changed'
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
      setStatusMsg(`Executed ${scenario_id}: ${JSON.stringify(res)}`);
      await loadSnapshot();
    } catch (err: any) {
      setStatusMsg(`Error: ${err.message}`);
    }
  };

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8 space-y-6">
      <PageHeader
        eyebrow="Live Walkthrough Mode"
        title="Conference Demonstration Controller"
        description="Execute the 5 repeatable Mysuru pilot scenarios live with synchronized WebSocket & notification updates."
        rightSlot={
          <span className="inline-flex items-center gap-2 px-4 py-2 rounded-xl bg-navy-900 text-teal-300 text-xs font-bold shadow-sm">
            <Radio className="w-3.5 h-3.5 animate-pulse" />
            {connected ? 'Live Demo Stream Active' : 'Connecting Stream...'}
          </span>
        }
      />

      {!canTrigger && (
        <div className="p-4 sm:p-5 rounded-2xl bg-amber-50 border border-amber-200 text-sm text-amber-950 flex flex-wrap items-center justify-between gap-3 shadow-sm">
          <span>
            Sign in as an Operator or Admin to trigger scenario mutations. Public viewers can
            watch live updates below.
          </span>
          <Link
            to="/login"
            className="px-4 py-2 rounded-xl bg-navy-900 hover:bg-navy-800 text-white text-xs font-bold"
          >
            Sign In to Control Demo
          </Link>
        </div>
      )}

      {statusMsg && (
        <div className="p-4 rounded-xl bg-teal-50 border border-teal-200 text-xs text-teal-900 font-mono break-all shadow-sm">
          {statusMsg}
        </div>
      )}

      <div className="grid sm:grid-cols-2 lg:grid-cols-5 gap-4">
        {SCENARIOS.map((sc) => {
          const isCurrent = activeScenario === sc.id;
          return (
            <button
              key={sc.id}
              type="button"
              disabled={!canTrigger}
              onClick={() => triggerScenario(sc.id)}
              className={`text-left bg-white rounded-2xl border p-5 shadow-sm transition-all disabled:opacity-60 flex flex-col justify-between gap-4 ${
                isCurrent
                  ? 'border-teal-500 ring-2 ring-teal-500/20 shadow-md'
                  : 'border-slate-200/90 hover:border-teal-400'
              }`}
            >
              <div className="space-y-2.5">
                <div className={`w-9 h-9 rounded-xl ${sc.color} text-white flex items-center justify-center shadow-sm`}>
                  <sc.icon className="w-4 h-4" />
                </div>
                <div className="font-display font-bold text-sm text-navy-900">{sc.title}</div>
                <p className="text-xs text-slate-600 leading-relaxed">{sc.desc}</p>
              </div>
              <span className="text-xs font-bold text-teal-700">
                {canTrigger ? 'Run Scenario →' : 'Login Required'}
              </span>
            </button>
          );
        })}
      </div>

      <div className="grid lg:grid-cols-12 gap-6 items-start">
        <div className="lg:col-span-8">
          <MysuruMap
            routes={routes}
            stops={stops}
            buses={buses}
            trafficEvents={events}
            heightClass="h-[500px]"
          />
        </div>
        <div className="lg:col-span-4 space-y-5">
          <div className="bg-white rounded-2xl border border-slate-200/90 p-5 shadow-sm space-y-3">
            <h2 className="font-display font-bold text-sm text-navy-900 flex items-center gap-2">
              <Activity className="w-4 h-4 text-teal-600" />
              Recent Notifications Dispatched
            </h2>
            {notifications.length === 0 ? (
              <p className="text-xs text-slate-500 py-2">No notifications triggered yet.</p>
            ) : (
              <div className="space-y-2.5">
                {notifications.map((n) => (
                  <div key={n.id} className="p-3 rounded-xl bg-slate-50 border border-slate-100 text-xs space-y-1">
                    <div className="font-bold text-navy-900">{n.title}</div>
                    <div className="text-slate-600 leading-relaxed">{n.message}</div>
                  </div>
                ))}
              </div>
            )}
          </div>

          <div className="bg-navy-950 text-slate-200 rounded-2xl p-5 space-y-3 border border-navy-800 shadow-sm">
            <div className="text-xs font-bold uppercase tracking-wider text-teal-400">
              Live WebSocket Event Stream
            </div>
            {wsLog.length === 0 ? (
              <div className="text-xs text-slate-400">Waiting for next telemetry tick...</div>
            ) : (
              <div className="space-y-2 max-h-52 overflow-y-auto text-[11px] font-mono pr-1">
                {wsLog.map((e) => (
                  <div key={e.event_id} className="border-b border-navy-800 pb-1.5">
                    <span className="text-teal-400">{e.event_type}</span> • {e.entity.id}
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
};
