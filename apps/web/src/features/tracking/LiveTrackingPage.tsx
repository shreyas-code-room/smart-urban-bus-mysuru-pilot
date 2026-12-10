import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  AlertTriangle,
  BatteryCharging,
  Bell,
  Bus as BusIcon,
  Clock,
  Download,
  MapPin,
  Play,
  QrCode,
  RefreshCw,
  Search,
  ShieldAlert,
  TrafficCone,
  Wifi,
  WifiOff,
  X,
} from 'lucide-react';
import { api } from '../../services/api';
import { useAuth } from '../../stores/authStore';
import { useLiveWs } from '../../hooks/useLiveWs';
import { BusStop, LiveBus, NotificationItem, RouteItem, TrafficEvent, WsEnvelope } from '../../types';
import { MysuruMap } from '../../components/MysuruMap';
import { DataSourceBadge } from '../../components/DataSourceBadge';

export const LiveTrackingPage: React.FC = () => {
  const { user } = useAuth();
  const [buses, setBuses] = useState<LiveBus[]>([]);
  const [routes, setRoutes] = useState<RouteItem[]>([]);
  const [stops, setStops] = useState<BusStop[]>([]);
  const [trafficEvents, setTrafficEvents] = useState<TrafficEvent[]>([]);
  const [notifications, setNotifications] = useState<NotificationItem[]>([]);
  const [publicOverview, setPublicOverview] = useState<any>(null);
  const [publicEta, setPublicEta] = useState<any[]>([]);
  const [publicEv, setPublicEv] = useState<any>(null);
  const [publicV2I, setPublicV2I] = useState<any>(null);
  const [publicAdas, setPublicAdas] = useState<any[]>([]);
  const [publicTab, setPublicTab] = useState<'eta' | 'ev' | 'v2i' | 'adas'>('eta');
  const [showQr, setShowQr] = useState(false);
  const [showVideo, setShowVideo] = useState(false);
  const [selectedRouteCode, setSelectedRouteCode] = useState<string>('');
  const [searchTerm, setSearchTerm] = useState<string>('');
  const [selectedBusCode, setSelectedBusCode] = useState<string | null>(null);
  const [selectedStopDetail, setSelectedStopDetail] = useState<any | null>(null);
  const [liveTickCount, setLiveTickCount] = useState(0);
  const [lastLiveSync, setLastLiveSync] = useState<string>('');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadSnapshot = useCallback(async () => {
    try {
      setError(null);
      const [b, r, s, t] = await Promise.all([
        api.getBuses(),
        api.getRoutes(),
        api.getStops(),
        api.getTrafficEvents(true),
      ]);
      setBuses(b);
      setRoutes(r);
      setStops(s);
      setTrafficEvents(t);
      setLastLiveSync(new Date().toLocaleTimeString());
      Promise.all([
        api.getPublicOverview?.().catch(() => null),
        api.getPublicEta?.().catch(() => []),
        api.getPublicEvStatus?.().catch(() => null),
        api.getPublicV2IJunctions?.().catch(() => null),
        api.getPublicAdasEvents?.().catch(() => []),
      ]).then(([ov, etaList, ev, v2i, adas]) => {
        if (ov) setPublicOverview(ov);
        if (Array.isArray(etaList)) setPublicEta(etaList);
        if (ev) setPublicEv(ev);
        if (v2i) setPublicV2I(v2i);
        if (Array.isArray(adas)) setPublicAdas(adas);
      });
    } catch (err: any) {
      setError(err.message || 'Unable to reach backend API on port 8000.');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadSnapshot();
  }, [loadSnapshot]);

  useEffect(() => {
    if (!user) {
      setNotifications([]);
      return;
    }
    api.getNotifications().then((list) => setNotifications(list.slice(0, 5))).catch(() => {});
  }, [user]);

  const handleWsEvent = useCallback((evt: WsEnvelope) => {
    if (evt.event_type === 'bus.location.updated') {
      const updated = evt.payload as LiveBus;
      setLiveTickCount((c) => c + 1);
      setLastLiveSync(new Date().toLocaleTimeString());
      setBuses((prev) => {
        const idx = prev.findIndex((b) => b.bus_code === updated.bus_code);
        if (idx === -1) return [...prev, updated];
        const next = [...prev];
        next[idx] = updated;
        return next;
      });
    } else if (evt.event_type === 'bus.status.changed') {
      setBuses((prev) =>
        prev.map((b) =>
          b.bus_code === evt.payload.bus_code
            ? {
                ...b,
                operational_status: evt.payload.operational_status,
                is_stale: Boolean(evt.payload.is_stale),
              }
            : b
        )
      );
    } else if (
      evt.event_type === 'traffic.event.created' ||
      evt.event_type === 'traffic.event.updated' ||
      evt.event_type === 'traffic.event.resolved'
    ) {
      api.getTrafficEvents(true).then(setTrafficEvents).catch(() => {});
    } else if (evt.event_type === 'notification.created' && evt.payload) {
      setNotifications((prev) => [evt.payload as NotificationItem, ...prev].slice(0, 5));
    }
  }, []);

  const { connected } = useLiveWs(handleWsEvent, loadSnapshot);

  useEffect(() => {
    if (connected) return;
    // Fallback polling only when WebSocket is disconnected
    const timer = window.setInterval(() => {
      api
        .getBuses()
        .then((list) => {
          setBuses(list);
          setLastLiveSync(new Date().toLocaleTimeString());
        })
        .catch(() => {});
    }, 3000);
    return () => window.clearInterval(timer);
  }, [connected]);

  const filteredBuses = useMemo(() => {
    return buses.filter((b) => {
      if (selectedRouteCode && b.route_code !== selectedRouteCode) return false;
      if (searchTerm.trim()) {
        const q = searchTerm.trim().toLowerCase();
        if (
          !b.bus_code.toLowerCase().includes(q) &&
          !b.display_name.toLowerCase().includes(q) &&
          !(b.route_code || '').toLowerCase().includes(q) &&
          !(b.next_stop_name || '').toLowerCase().includes(q)
        ) {
          return false;
        }
      }
      return true;
    });
  }, [buses, selectedRouteCode, searchTerm]);

  const selectedBus = useMemo(
    () => buses.find((b) => b.bus_code === selectedBusCode) || null,
    [buses, selectedBusCode]
  );

  const activeRoute = useMemo(
    () =>
      routes.find(
        (r) => r.route_code === (selectedRouteCode || selectedBus?.route_code || '')
      ) || null,
    [routes, selectedRouteCode, selectedBus]
  );

  const handleSelectStop = useCallback(async (stop: BusStop) => {
    setSelectedBusCode(null);
    try {
      const detail = await api.getStopDetail(stop.id);
      setSelectedStopDetail(detail);
    } catch {
      setSelectedStopDetail({ stop, routes: [], approaching_buses: [] });
    }
  }, []);

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-6 space-y-5">
      {user && (
        <div className="bg-navy-900 text-white rounded-2xl p-4 shadow-sm flex flex-col lg:flex-row lg:items-center justify-between gap-3">
          <div className="flex items-start gap-3">
            <Bell className="w-5 h-5 text-teal-400 shrink-0 mt-0.5" />
            <div className="space-y-1">
              <div className="text-xs font-bold uppercase tracking-wider text-teal-300">
                Signed in as {user.name} ({user.role.toUpperCase()})
              </div>
              {notifications.length > 0 ? (
                <div className="text-xs text-slate-200">
                  Latest Alert: <span className="font-semibold text-white">{notifications[0].title}</span> — {notifications[0].message}
                </div>
              ) : (
                <div className="text-xs text-slate-300">
                  Live WebSocket alerts active for subscribed Mysuru corridors &amp; stops.
                </div>
              )}
            </div>
          </div>
          <div className="flex flex-wrap items-center gap-2 shrink-0">
            <Link
              to="/routes"
              className="px-3 py-1.5 rounded-xl bg-navy-800 hover:bg-navy-700 text-xs font-semibold text-teal-300"
            >
              My Routes &amp; ETA
            </Link>
            {(user.role === 'admin' || user.role === 'operator') && (
              <>
                <Link
                  to="/control-centre"
                  className="px-3 py-1.5 rounded-xl bg-teal-600 hover:bg-teal-500 text-xs font-semibold text-white"
                >
                  Control Centre
                </Link>
                <Link
                  to="/admin"
                  className="px-3 py-1.5 rounded-xl bg-white text-navy-900 hover:bg-slate-100 text-xs font-semibold"
                >
                  Admin Panel
                </Link>
              </>
            )}
          </div>
        </div>
      )}

      {/* Compact Live Status & Route Filter Bar */}
      <div className="bg-white rounded-2xl border border-slate-200/90 p-4 shadow-sm space-y-3.5">
        <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-3">
          <div>
            <h1 className="font-display text-xl sm:text-2xl font-bold text-navy-900">
              Mysuru Live Bus Map
            </h1>
            <p className="text-xs sm:text-sm text-slate-500">
              Real OpenStreetMap corridors • Click any route pill, bus marker, or stop pin
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2.5">
            <span
              className={`inline-flex items-center gap-2 px-3 py-1.5 rounded-xl text-xs font-semibold border ${
                connected
                  ? 'bg-emerald-50 text-emerald-700 border-emerald-200'
                  : 'bg-amber-50 text-amber-700 border-amber-200'
              }`}
            >
              {connected ? (
                <Wifi className="w-3.5 h-3.5" />
              ) : (
                <WifiOff className="w-3.5 h-3.5" />
              )}
              {connected ? 'Live Stream' : 'Polling Sync'}
              {lastLiveSync && (
                <span className="text-[11px] opacity-80 tabular-nums">
                  • {lastLiveSync} {liveTickCount > 0 ? `(#${liveTickCount})` : ''}
                </span>
              )}
            </span>

            <button
              type="button"
              onClick={() => setShowVideo(true)}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-teal-600 hover:bg-teal-700 text-xs font-semibold text-white transition-colors"
            >
              <Play className="w-3.5 h-3.5" />
              Demo Video
            </button>

            <button
              type="button"
              onClick={() => setShowQr(true)}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-navy-900 hover:bg-navy-800 text-xs font-semibold text-white transition-colors"
            >
              <QrCode className="w-3.5 h-3.5 text-teal-400" />
              QR Code
            </button>

            <button
              onClick={loadSnapshot}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-slate-100 hover:bg-slate-200 text-xs font-semibold text-navy-900 transition-colors"
            >
              <RefreshCw className="w-3.5 h-3.5" />
              Sync
            </button>
          </div>
        </div>

        {/* Route Filter Pills + Search */}
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 pt-2 border-t border-slate-100">
          <div className="flex flex-wrap items-center gap-2">
            <button
              type="button"
              onClick={() => setSelectedRouteCode('')}
              className={`px-3.5 py-1.5 rounded-xl text-xs font-bold border transition-colors ${
                selectedRouteCode === ''
                  ? 'bg-navy-900 text-white border-navy-900'
                  : 'bg-slate-50 text-slate-700 border-slate-200 hover:bg-slate-100'
              }`}
            >
              All Routes ({routes.length})
            </button>
            {routes.map((r) => (
              <button
                key={r.id}
                type="button"
                onClick={() => setSelectedRouteCode(r.route_code)}
                className={`px-3.5 py-1.5 rounded-xl text-xs font-bold border transition-colors ${
                  selectedRouteCode === r.route_code
                    ? 'bg-teal-600 text-white border-teal-600 shadow-sm'
                    : 'bg-slate-50 text-slate-700 border-slate-200 hover:bg-slate-100'
                }`}
              >
                {r.route_code}
              </button>
            ))}
          </div>

          <div className="relative w-full sm:w-64">
            <Search className="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
            <input
              type="text"
              value={searchTerm}
              onChange={(e) => setSearchTerm(e.target.value)}
              placeholder="Search Bus ID or Stop..."
              className="w-full pl-9 pr-3 py-2 text-xs sm:text-sm border border-slate-200 rounded-xl focus:outline-none focus:ring-2 focus:ring-teal-500"
            />
          </div>
        </div>
      </div>

      {error && (
        <div className="p-4 rounded-xl bg-red-50 border border-red-200 text-red-700 text-sm">
          {error}
        </div>
      )}

      {/* Map + Clean Inspector */}
      <div className="grid lg:grid-cols-12 gap-6 items-start">
        <div className="lg:col-span-8 space-y-4">
          <MysuruMap
            routes={routes}
            stops={stops}
            buses={filteredBuses}
            trafficEvents={trafficEvents}
            selectedBusCode={selectedBusCode}
            selectedRouteCode={selectedRouteCode || null}
            selectedStopId={selectedStopDetail?.stop?.id || null}
            onSelectBus={(bus) => {
              setSelectedStopDetail(null);
              setSelectedBusCode(bus.bus_code);
            }}
            onSelectStop={handleSelectStop}
            heightClass="h-[540px]"
          />

          {/* Compact Live Bus Cards */}
          <div className="grid sm:grid-cols-2 xl:grid-cols-3 gap-3">
            {loading ? (
              <div className="col-span-3 p-6 text-center text-sm text-slate-500 bg-white rounded-2xl border border-slate-200">
                Loading Mysuru pilot fleet...
              </div>
            ) : filteredBuses.length === 0 ? (
              <div className="col-span-3 p-6 text-center text-sm text-slate-500 bg-white rounded-2xl border border-slate-200">
                No buses match the current filter.
              </div>
            ) : (
              filteredBuses.map((bus) => {
                const isSelected = selectedBusCode === bus.bus_code;
                return (
                  <button
                    key={bus.bus_code}
                    type="button"
                    onClick={() => {
                      setSelectedStopDetail(null);
                      setSelectedBusCode(bus.bus_code);
                    }}
                    className={`text-left p-3.5 rounded-2xl border transition-all bg-white shadow-sm ${
                      isSelected
                        ? 'border-teal-500 ring-2 ring-teal-500/20 shadow-md'
                        : 'border-slate-200/90 hover:border-slate-300'
                    }`}
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-display font-bold text-sm text-navy-900">
                        {bus.bus_code}
                      </span>
                      <span
                        className={`px-2 py-0.5 rounded-full text-[10px] font-bold ${
                          bus.is_stale
                            ? 'bg-slate-200 text-slate-700'
                            : bus.traffic_status === 'NORMAL'
                            ? 'bg-emerald-50 text-emerald-700 border border-emerald-200'
                            : 'bg-red-50 text-red-700 border border-red-200'
                        }`}
                      >
                        {bus.is_stale ? 'STALE' : bus.traffic_status}
                      </span>
                    </div>
                    <div className="text-xs text-slate-500 mt-1 truncate">
                      {bus.route_code} → {bus.next_stop_name || 'En route'}
                    </div>
                    <div className="mt-2 pt-2 border-t border-slate-100 flex items-center justify-between text-xs font-semibold tabular-nums">
                      <span className="text-slate-700">{bus.current_speed.toFixed(1)} km/h</span>
                      <span className="text-teal-700">
                        {bus.eta_seconds != null
                          ? `ETA ${Math.max(1, Math.round(bus.eta_seconds / 60))} min`
                          : '--'}
                      </span>
                    </div>
                  </button>
                );
              })
            )}
          </div>
        </div>

        {/* Right Panel: Selected Bus, Selected Stop, or Active Route Stops */}
        <aside className="lg:col-span-4 bg-white rounded-2xl border border-slate-200/90 p-5 shadow-sm space-y-4 lg:sticky lg:top-20">
          {selectedBus ? (
            <>
              <div className="flex items-start justify-between gap-2 border-b border-slate-100 pb-3.5">
                <div>
                  <div className="flex items-center gap-2">
                    <div className="w-8 h-8 rounded-lg bg-teal-50 text-teal-600 flex items-center justify-center">
                      <BusIcon className="w-4 h-4" />
                    </div>
                    <h2 className="font-display text-xl font-bold text-navy-900">
                      {selectedBus.bus_code}
                    </h2>
                  </div>
                  <p className="text-xs text-slate-500 mt-1">{selectedBus.display_name}</p>
                </div>
                <DataSourceBadge
                  sourceType={selectedBus.data_source}
                  simulationFlag={selectedBus.simulation_flag}
                />
              </div>

              {selectedBus.is_stale && (
                <div className="p-3 rounded-xl bg-amber-50 border border-amber-200 text-amber-900 text-xs flex items-start gap-2">
                  <AlertTriangle className="w-4 h-4 shrink-0 mt-0.5 text-amber-600" />
                  <span>
                    GPS offline. Last update:{' '}
                    {selectedBus.last_updated_at
                      ? new Date(selectedBus.last_updated_at).toLocaleTimeString()
                      : 'unknown'}
                    .
                  </span>
                </div>
              )}

              <dl className="grid grid-cols-2 gap-2.5 text-sm">
                <div className="bg-slate-50 p-3 rounded-xl">
                  <dt className="text-[10px] font-bold text-slate-500 uppercase">Route</dt>
                  <dd className="font-bold text-navy-900 mt-0.5">{selectedBus.route_code || 'N/A'}</dd>
                </div>
                <div className="bg-slate-50 p-3 rounded-xl">
                  <dt className="text-[10px] font-bold text-slate-500 uppercase">Speed</dt>
                  <dd className="font-bold text-navy-900 mt-0.5 tabular-nums">
                    {selectedBus.current_speed.toFixed(1)} km/h
                  </dd>
                </div>
                <div className="col-span-2 bg-slate-50 p-3 rounded-xl">
                  <dt className="text-[10px] font-bold text-slate-500 uppercase">
                    Live Coordinates (Updates Automatically)
                  </dt>
                  <dd className="font-mono text-xs font-semibold text-navy-900 mt-0.5 tabular-nums">
                    {selectedBus.latitude?.toFixed(6) ?? '--'},{' '}
                    {selectedBus.longitude?.toFixed(6) ?? '--'}
                  </dd>
                </div>
                <div className="col-span-2 bg-slate-50 p-3 rounded-xl">
                  <dt className="text-[10px] font-bold text-slate-500 uppercase">Next Stop</dt>
                  <dd className="font-bold text-navy-900 mt-0.5">
                    {selectedBus.next_stop_name || 'Terminus'}{' '}
                    <span className="text-slate-500 font-medium text-xs tabular-nums">
                      ({(selectedBus.distance_to_next_stop_m / 1000).toFixed(2)} km)
                    </span>
                  </dd>
                </div>
                <div className="bg-teal-50 border border-teal-200/70 p-3 rounded-xl">
                  <dt className="text-[10px] font-bold text-teal-700 uppercase">ETA</dt>
                  <dd className="font-display font-bold text-teal-900 text-lg tabular-nums">
                    {selectedBus.eta_seconds != null
                      ? `${Math.max(1, Math.round(selectedBus.eta_seconds / 60))} min`
                      : '--'}
                  </dd>
                </div>
                <div className="bg-slate-50 p-3 rounded-xl">
                  <dt className="text-[10px] font-bold text-slate-500 uppercase">Delay</dt>
                  <dd
                    className={`font-display font-bold text-lg tabular-nums ${
                      selectedBus.delay_seconds >= 300 ? 'text-red-600' : 'text-navy-900'
                    }`}
                  >
                    +{Math.round(selectedBus.delay_seconds / 60)} min
                  </dd>
                </div>
              </dl>

              <div className="text-xs text-slate-500 flex justify-between pt-2 border-t border-slate-100">
                <span>Last GPS Update</span>
                <span className="font-semibold text-slate-700 tabular-nums">
                  {selectedBus.last_updated_at
                    ? new Date(selectedBus.last_updated_at).toLocaleTimeString()
                    : 'N/A'}
                </span>
              </div>
            </>
          ) : selectedStopDetail ? (
            <div className="space-y-3.5">
              <div className="border-b border-slate-100 pb-3">
                <div className="flex items-center gap-2 text-navy-900">
                  <MapPin className="w-4 h-4 text-teal-600" />
                  <h2 className="font-display text-lg font-bold">
                    {selectedStopDetail.stop.stop_name}
                  </h2>
                </div>
                <p className="text-xs text-slate-500 mt-0.5">
                  {selectedStopDetail.stop.stop_code} •{' '}
                  {selectedStopDetail.stop.landmark || 'Mysuru Corridor'}
                </p>
              </div>
              <h3 className="text-xs font-bold uppercase tracking-wider text-slate-500">
                Approaching Buses
              </h3>
              {selectedStopDetail.approaching_buses.length === 0 ? (
                <p className="text-sm text-slate-500">No active buses approaching this stop.</p>
              ) : (
                <div className="space-y-2">
                  {selectedStopDetail.approaching_buses.map((ab: any) => (
                    <div
                      key={`${ab.bus_code}-${ab.route_code}`}
                      className="p-3 rounded-xl border border-slate-200 bg-slate-50 flex items-center justify-between"
                    >
                      <div>
                        <div className="font-bold text-navy-900 text-sm">
                          {ab.bus_code} ({ab.route_code})
                        </div>
                        <div className="text-xs text-slate-500">Traffic: {ab.traffic_status}</div>
                      </div>
                      <span className="text-xs font-bold text-teal-700 bg-teal-50 px-2.5 py-1 rounded-full border border-teal-200">
                        {ab.eta_seconds != null
                          ? `${Math.max(1, Math.round(ab.eta_seconds / 60))} min`
                          : '--'}
                      </span>
                    </div>
                  ))}
                </div>
              )}
            </div>
          ) : activeRoute ? (
            <div className="space-y-3.5">
              <div className="border-b border-slate-100 pb-3">
                <div className="text-xs font-bold uppercase tracking-wider text-teal-600">
                  {activeRoute.route_code} Corridor Stops
                </div>
                <h2 className="font-display text-base font-bold text-navy-900 mt-0.5">
                  {activeRoute.route_name}
                </h2>
                <div className="text-xs text-slate-500 mt-1">
                  {(activeRoute.total_distance / 1000).toFixed(2)} km •{' '}
                  {Math.round(activeRoute.estimated_duration / 60)} min baseline
                </div>
              </div>
              <div className="space-y-2 max-h-80 overflow-y-auto pr-1">
                {activeRoute.stops.map((st) => (
                  <button
                    key={st.id}
                    type="button"
                    onClick={() =>
                      handleSelectStop({
                        id: st.stop_id,
                        stop_code: st.stop_code,
                        stop_name: st.stop_name,
                        latitude: st.latitude,
                        longitude: st.longitude,
                        landmark: st.landmark,
                        source_type: 'OSM',
                        verification_status: 'VERIFIED',
                        is_active: true,
                      })
                    }
                    className="w-full text-left p-2.5 rounded-xl bg-slate-50 hover:bg-teal-50 border border-slate-100 flex items-center justify-between gap-2 transition-colors"
                  >
                    <div className="flex items-center gap-2.5">
                      <span className="w-5 h-5 rounded-full bg-navy-900 text-white text-[10px] font-bold flex items-center justify-center shrink-0">
                        {st.stop_sequence}
                      </span>
                      <span className="text-xs font-semibold text-navy-900">{st.stop_name}</span>
                    </div>
                    <span className="text-[11px] text-slate-500 tabular-nums shrink-0">
                      {(st.distance_from_start_m / 1000).toFixed(1)} km
                    </span>
                  </button>
                ))}
              </div>
            </div>
          ) : (
            <div className="py-12 text-center space-y-2.5 text-slate-500">
              <Clock className="w-8 h-8 mx-auto text-teal-500" />
              <div className="font-display font-bold text-navy-900 text-sm">
                Live Mysuru Fleet Active
              </div>
              <p className="text-xs max-w-xs mx-auto leading-relaxed">
                Select a bus pill on the map (or click a route filter above) to inspect live
                GPS coordinates, speed, ETA, and corridor stops.
              </p>
            </div>
          )}
        </aside>
      </div>

      {/* Public Summary KPIs (No Login Required) */}
      {publicOverview && (
        <section className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-3.5">
          {[
            {
              label: 'Fleet Active / Total',
              value: `${publicOverview.active_buses} / ${publicOverview.total_buses}`,
              icon: BusIcon,
            },
            {
              label: 'Delayed / Stale',
              value: `${publicOverview.delayed_buses} / ${publicOverview.stale_buses}`,
              icon: Clock,
            },
            {
              label: 'Traffic Incidents',
              value: publicOverview.active_traffic_incidents,
              icon: AlertTriangle,
            },
            {
              label: 'ADAS Alerts',
              value: publicOverview.active_adas_alerts,
              icon: ShieldAlert,
            },
            {
              label: 'V2I Approved / Req',
              value: `${publicOverview.v2i_approved} / ${publicOverview.v2i_priority_requests}`,
              icon: TrafficCone,
            },
            {
              label: 'Avg EV Battery',
              value: `${publicOverview.avg_battery_pct}%`,
              icon: BatteryCharging,
            },
          ].map((k) => {
            const Icon = k.icon;
            return (
              <div
                key={k.label}
                className="bg-white rounded-2xl border border-slate-200/90 p-3.5 shadow-sm flex items-center justify-between gap-2"
              >
                <div>
                  <div className="text-[11px] font-semibold text-slate-500">{k.label}</div>
                  <div className="font-display text-lg font-bold text-navy-900 tabular-nums mt-0.5">
                    {k.value}
                  </div>
                </div>
                <Icon className="w-4 h-4 text-teal-600 shrink-0" />
              </div>
            );
          })}
        </section>
      )}

      {/* Public Smart Corridor Snapshots (ETA, EV, V2I, ADAS) */}
      <section className="bg-white rounded-2xl border border-slate-200/90 p-5 shadow-sm space-y-4">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 border-b border-slate-100 pb-3">
          <div>
            <h2 className="font-display text-base font-bold text-navy-900">
              Public Smart Corridor Telemetry &amp; Infrastructure
            </h2>
            <p className="text-xs text-slate-500">
              Open read-only view for passengers &amp; visitors • Simulated pilot data clearly labeled
            </p>
          </div>
          <div className="flex flex-wrap gap-1.5">
            {(
              [
                ['eta', 'Upcoming ETAs'],
                ['ev', 'EV Monitoring'],
                ['v2i', 'V2I Junctions'],
                ['adas', 'ADAS & Traffic'],
              ] as const
            ).map(([id, label]) => (
              <button
                key={id}
                type="button"
                onClick={() => setPublicTab(id)}
                className={`px-3 py-1.5 rounded-xl text-xs font-semibold transition-colors ${
                  publicTab === id
                    ? 'bg-navy-900 text-white'
                    : 'bg-slate-100 text-slate-700 hover:bg-slate-200'
                }`}
              >
                {label}
              </button>
            ))}
          </div>
        </div>

        {publicTab === 'eta' && (
          <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-3">
            {publicEta.length === 0 ? (
              <div className="text-xs text-slate-500 py-4 col-span-full">
                No upcoming stop ETA predictions available yet.
              </div>
            ) : (
              publicEta.slice(0, 6).map((item, idx) => (
                <div
                  key={`${item.bus_code}-${item.stop_code}-${idx}`}
                  className="p-3 rounded-xl bg-slate-50 border border-slate-100 flex items-center justify-between gap-2"
                >
                  <div>
                    <div className="text-xs font-bold text-navy-900">
                      {item.bus_code} → {item.stop_name}
                    </div>
                    <div className="text-[11px] text-slate-500">
                      Route {item.route_code || '—'} • Delay {Math.round(item.delay_seconds / 60)}m
                    </div>
                  </div>
                  <span className="px-2.5 py-1 rounded-lg bg-teal-100 text-teal-800 text-xs font-bold tabular-nums">
                    {Math.max(1, Math.round(item.eta_seconds / 60))} min
                  </span>
                </div>
              ))
            )}
          </div>
        )}

        {publicTab === 'ev' && (
          <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-3">
            {(publicEv?.batteries || []).length === 0 ? (
              <div className="text-xs text-slate-500 py-4 col-span-full">
                No EV battery telemetry available yet.
              </div>
            ) : (
              (publicEv?.batteries || []).map((b: any) => (
                <div
                  key={b.bus_code}
                  className="p-3 rounded-xl bg-slate-50 border border-slate-100 flex items-center justify-between gap-2"
                >
                  <div>
                    <div className="text-xs font-bold text-navy-900">{b.bus_code}</div>
                    <div className="text-[11px] text-slate-500">
                      Range ~{Math.round(b.estimated_range_km)} km • {b.charging_status}
                    </div>
                  </div>
                  <span className="px-2.5 py-1 rounded-lg bg-emerald-100 text-emerald-800 text-xs font-bold tabular-nums">
                    {Math.round(b.battery_pct)}%
                  </span>
                </div>
              ))
            )}
          </div>
        )}

        {publicTab === 'v2i' && (
          <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-3">
            {(publicV2I?.junctions || []).length === 0 ? (
              <div className="text-xs text-slate-500 py-4 col-span-full">
                No V2I junction telemetry available yet.
              </div>
            ) : (
              (publicV2I?.junctions || []).map((j: any) => (
                <div
                  key={j.junction_code}
                  className="p-3 rounded-xl bg-slate-50 border border-slate-100 space-y-1"
                >
                  <div className="text-xs font-bold text-navy-900">{j.junction_name}</div>
                  <div className="text-[11px] text-slate-500">
                    {j.rsu_code} • Signal: <span className="font-semibold text-navy-900">{j.signal_phase}</span>
                  </div>
                </div>
              ))
            )}
          </div>
        )}

        {publicTab === 'adas' && (
          <div className="grid sm:grid-cols-2 gap-3">
            {publicAdas.length === 0 && trafficEvents.length === 0 ? (
              <div className="text-xs text-slate-500 py-4 col-span-full">
                No active ADAS or traffic events.
              </div>
            ) : (
              <>
                {publicAdas.slice(0, 4).map((e: any) => (
                  <div
                    key={e.id}
                    className="p-3 rounded-xl bg-rose-50 border border-rose-100 text-xs space-y-0.5"
                  >
                    <div className="font-bold text-rose-900">
                      [{e.severity}] {e.event_label} ({e.bus_code})
                    </div>
                    <div className="text-[11px] text-rose-700">{e.message}</div>
                  </div>
                ))}
                {trafficEvents.slice(0, 4).map((te) => (
                  <div
                    key={te.id}
                    className="p-3 rounded-xl bg-amber-50 border border-amber-100 text-xs space-y-0.5"
                  >
                    <div className="font-bold text-amber-900">
                      Traffic [{te.severity}] • {te.road_name || te.id}
                    </div>
                    <div className="text-[11px] text-amber-800">{te.notes || 'Simulated traffic incident'}</div>
                  </div>
                ))}
              </>
            )}
          </div>
        )}
      </section>

      {/* Demo Video Modal */}
      {showVideo && (
        <div className="fixed inset-0 z-50 bg-navy-950/75 backdrop-blur-sm flex items-center justify-center p-4">
          <div className="bg-white rounded-2xl border border-slate-200 p-5 max-w-4xl w-full shadow-2xl space-y-4">
            <div className="flex items-center justify-between">
              <h3 className="font-display font-bold text-base text-navy-900">
                Smart Urban Bus – Mysuru Pilot Demo Video
              </h3>
              <button
                type="button"
                onClick={() => setShowVideo(false)}
                className="p-1.5 rounded-lg hover:bg-slate-100 text-slate-500"
                aria-label="Close Video Modal"
              >
                <X className="w-4 h-4" />
              </button>
            </div>
            <video
              controls
              autoPlay
              playsInline
              src="/demo-video.mp4"
              className="w-full rounded-xl bg-navy-950 aspect-video"
            >
              Your browser does not support HTML5 video playback.
            </video>
          </div>
        </div>
      )}

      {/* Public Website QR Code Modal */}
      {showQr && (
        <div className="fixed inset-0 z-50 bg-navy-950/60 backdrop-blur-sm flex items-center justify-center p-4">
          <div className="bg-white rounded-2xl border border-slate-200 p-6 max-w-sm w-full shadow-xl space-y-4 text-center">
            <div className="flex items-center justify-between">
              <h3 className="font-display font-bold text-base text-navy-900">
                Scan to Open Public Dashboard
              </h3>
              <button
                type="button"
                onClick={() => setShowQr(false)}
                className="p-1.5 rounded-lg hover:bg-slate-100 text-slate-500"
                aria-label="Close QR Modal"
              >
                <X className="w-4 h-4" />
              </button>
            </div>
            <img
              src="/smart-urban-bus-qr.png"
              alt="QR Code for https://smart-urban-bus-mysuru-pilot.onrender.com/"
              className="w-56 h-56 mx-auto rounded-xl border border-slate-200 p-2 bg-white"
            />
            <p className="text-xs text-slate-600 break-all">
              https://smart-urban-bus-mysuru-pilot.onrender.com/
            </p>
            <a
              href="/smart-urban-bus-qr.png"
              download="smart-urban-bus-mysuru-qr.png"
              className="inline-flex items-center justify-center gap-2 w-full py-2.5 rounded-xl bg-teal-600 hover:bg-teal-700 text-white text-xs font-bold transition-colors"
            >
              <Download className="w-4 h-4" />
              Download High-Res PNG
            </a>
          </div>
        </div>
      )}
    </div>
  );
};
