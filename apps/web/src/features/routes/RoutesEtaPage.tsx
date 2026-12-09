import React, { useEffect, useState } from 'react';
import { Brain, Clock, MapPin, Route as RouteIcon, Search } from 'lucide-react';
import { api } from '../../services/api';
import { BusEtaSummary, BusStop, LiveBus, RouteItem } from '../../types';
import { MysuruMap } from '../../components/MysuruMap';
import { DataSourceBadge } from '../../components/DataSourceBadge';
import { PageHeader } from '../../components/PageHeader';

export const RoutesEtaPage: React.FC = () => {
  const [routes, setRoutes] = useState<RouteItem[]>([]);
  const [stops, setStops] = useState<BusStop[]>([]);
  const [buses, setBuses] = useState<LiveBus[]>([]);
  const [search, setSearch] = useState('');
  const [selectedRoute, setSelectedRoute] = useState<RouteItem | null>(null);
  const [selectedBusCode, setSelectedBusCode] = useState<string>('');
  const [busEta, setBusEta] = useState<BusEtaSummary | null>(null);
  const [analytics, setAnalytics] = useState<any>(null);

  useEffect(() => {
    api.getRoutes(search).then((r) => {
      setRoutes(r);
      if (!selectedRoute && r.length > 0) setSelectedRoute(r[0]);
    });
    api.getStops(search).then(setStops).catch(() => {});
  }, [search]);

  useEffect(() => {
    const loadBuses = () => {
      api.getBuses().then((list) => {
        setBuses(list);
        if (!selectedBusCode && list.length > 0) {
          setSelectedBusCode(list[0].bus_code);
        }
      }).catch(() => {});
    };
    loadBuses();
    const timer = window.setInterval(loadBuses, 4000);
    return () => window.clearInterval(timer);
  }, []);

  useEffect(() => {
    if (!selectedBusCode) return;
    api.getBusEta(selectedBusCode).then(setBusEta).catch(() => {});
  }, [selectedBusCode, buses]);

  useEffect(() => {
    api.getPredictionAnalytics().then(setAnalytics).catch(() => {});
  }, []);

  const routeBuses = selectedRoute
    ? buses.filter((b) => b.route_code === selectedRoute.route_code)
    : buses;

  const maxEtaSec = Math.max(
    60,
    ...(busEta?.stops.map((s) => Math.max(s.eta_seconds, s.reference_eta_seconds)) || [60])
  );

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8 space-y-6">
      <PageHeader
        eyebrow="Corridors & Arrival Prediction"
        title="Routes, Stop Timelines & Live ETA"
        description="Inspect verified Mysuru road corridors, ordered stops, and baseline vs traffic-adjusted arrival predictions."
        rightSlot={
          <div className="relative w-full sm:w-72">
            <Search className="w-4 h-4 text-slate-400 absolute left-3.5 top-1/2 -translate-y-1/2" />
            <input
              type="text"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search routes or stops..."
              className="w-full pl-10 pr-4 py-2.5 text-sm border border-slate-200 rounded-xl bg-white shadow-sm focus:outline-none focus:ring-2 focus:ring-teal-500"
            />
          </div>
        }
      />

      {/* Route Cards + Map */}
      <div className="grid lg:grid-cols-12 gap-6 items-start">
        <div className="lg:col-span-5 space-y-3.5">
          {routes.map((route) => {
            const isActive = selectedRoute?.id === route.id;
            return (
              <button
                key={route.id}
                type="button"
                onClick={() => {
                  setSelectedRoute(route);
                  if (route.assigned_buses.length > 0) {
                    setSelectedBusCode(route.assigned_buses[0]);
                  }
                }}
                className={`w-full text-left p-5 rounded-2xl border bg-white transition-all shadow-sm ${
                  isActive
                    ? 'border-teal-500 ring-2 ring-teal-500/20 shadow-md'
                    : 'border-slate-200/90 hover:border-slate-300'
                }`}
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="inline-flex items-center gap-2 font-display font-bold text-base text-navy-900">
                    <RouteIcon className="w-4 h-4 text-teal-600" />
                    {route.route_code}
                  </span>
                  <DataSourceBadge
                    sourceType={route.source_type}
                    simulationFlag={true}
                    labelOverride="OSM ROAD"
                  />
                </div>
                <div className="text-sm font-semibold text-slate-800 mt-1.5">{route.route_name}</div>
                <div className="mt-3 flex flex-wrap gap-2 text-xs text-slate-600 tabular-nums">
                  <span className="bg-slate-100 px-2.5 py-1 rounded-md font-medium">
                    {(route.total_distance / 1000).toFixed(2)} km
                  </span>
                  <span className="bg-slate-100 px-2.5 py-1 rounded-md font-medium">
                    {route.stops.length} stops
                  </span>
                  <span className="bg-slate-100 px-2.5 py-1 rounded-md font-medium">
                    {Math.round(route.estimated_duration / 60)} min baseline
                  </span>
                </div>
                <div className="mt-2.5 text-xs text-teal-700 font-semibold">
                  Buses: {route.assigned_buses.join(', ') || 'None'}
                </div>
              </button>
            );
          })}
        </div>

        <div className="lg:col-span-7 space-y-5">
          <MysuruMap
            routes={routes}
            stops={stops}
            buses={routeBuses}
            selectedRouteCode={selectedRoute?.route_code || null}
            onSelectBus={(b) => setSelectedBusCode(b.bus_code)}
            heightClass="h-[380px]"
          />

          {selectedRoute && (
            <div className="bg-white rounded-2xl border border-slate-200/90 p-6 shadow-sm space-y-4">
              <h2 className="font-display text-base font-bold text-navy-900">
                Stop Sequence — {selectedRoute.route_code}
              </h2>
              <div className="relative pl-4 space-y-3">
                <div className="absolute left-[27px] top-3 bottom-3 w-0.5 bg-teal-200" />
                {selectedRoute.stops.map((st) => (
                  <div key={st.id} className="relative flex items-center gap-3 pl-8">
                    <span className="absolute left-0 w-6 h-6 rounded-full bg-navy-900 text-white text-xs font-bold flex items-center justify-center ring-4 ring-white">
                      {st.stop_sequence}
                    </span>
                    <div className="bg-slate-50 border border-slate-100 rounded-xl px-4 py-2.5 flex-1 flex items-center justify-between gap-2">
                      <div>
                        <div className="text-sm font-bold text-navy-900 flex items-center gap-1.5">
                          <MapPin className="w-3.5 h-3.5 text-teal-600" />
                          {st.stop_name}
                        </div>
                        <div className="text-xs text-slate-500">{st.stop_code}</div>
                      </div>
                      <span className="text-xs font-semibold text-slate-600 tabular-nums">
                        {(st.distance_from_start_m / 1000).toFixed(2)} km
                      </span>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      </div>

      {/* Live ETA Prediction Comparison */}
      <div className="bg-white rounded-2xl border border-slate-200/90 p-6 shadow-sm space-y-5">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 border-b border-slate-100 pb-4">
          <div className="flex items-center gap-2">
            <Clock className="w-5 h-5 text-teal-600" />
            <div>
              <h2 className="font-display text-lg font-bold text-navy-900">
                Live Stop ETA Prediction (Baseline vs Traffic-Adjusted)
              </h2>
              <p className="text-xs text-slate-500">
                Updates dynamically with bus speed and corridor traffic incidents
              </p>
            </div>
          </div>

          <select
            aria-label="Select bus for ETA breakdown"
            value={selectedBusCode}
            onChange={(e) => setSelectedBusCode(e.target.value)}
            className="px-3.5 py-2 text-sm border border-slate-200 rounded-xl bg-white font-semibold text-navy-900"
          >
            {buses.map((b) => (
              <option key={b.bus_code} value={b.bus_code}>
                {b.bus_code} ({b.route_code})
              </option>
            ))}
          </select>
        </div>

        {busEta && busEta.stops.length > 0 ? (
          <div className="grid md:grid-cols-2 gap-6 items-start">
            <div className="space-y-3.5">
              {busEta.stops.map((st) => {
                const refPct = Math.max(8, Math.round((st.reference_eta_seconds / maxEtaSec) * 100));
                const predPct = Math.max(8, Math.round((st.eta_seconds / maxEtaSec) * 100));
                return (
                  <div key={st.stop_id} className="space-y-1.5">
                    <div className="flex justify-between text-xs">
                      <span className="font-bold text-navy-900">
                        {st.stop_sequence}. {st.stop_name}
                      </span>
                      <span className="tabular-nums text-slate-600">
                        Ref {Math.max(1, Math.round(st.reference_eta_seconds / 60))}m →{' '}
                        <strong className="text-teal-700">
                          {Math.max(1, Math.round(st.eta_seconds / 60))}m
                        </strong>
                      </span>
                    </div>
                    <div className="space-y-1">
                      <div className="h-2 bg-slate-100 rounded-full overflow-hidden">
                        <div className="h-full bg-slate-400 rounded-full" style={{ width: `${refPct}%` }} />
                      </div>
                      <div className="h-2 bg-slate-100 rounded-full overflow-hidden">
                        <div
                          className={`h-full rounded-full ${st.delay_seconds >= 300 ? 'bg-red-500' : 'bg-teal-600'}`}
                          style={{ width: `${predPct}%` }}
                        />
                      </div>
                    </div>
                  </div>
                );
              })}
            </div>

            {analytics && (
              <div className="bg-slate-50 rounded-xl border border-slate-200 p-4 space-y-3">
                <div className="flex items-center gap-2 font-display font-bold text-sm text-navy-900">
                  <Brain className="w-4 h-4 text-teal-600" />
                  Offline ML Benchmark Summary
                </div>
                <p className="text-xs text-slate-600 leading-relaxed">
                  {analytics.transparency_note}
                </p>
                <div className="grid grid-cols-3 gap-2 text-center">
                  <div className="bg-white rounded-lg p-2.5 border border-slate-200">
                    <div className="text-[10px] text-slate-500">MAE</div>
                    <div className="font-bold text-teal-700 text-sm">
                      {analytics.mae_seconds != null ? `${analytics.mae_seconds}s` : '--'}
                    </div>
                  </div>
                  <div className="bg-white rounded-lg p-2.5 border border-slate-200">
                    <div className="text-[10px] text-slate-500">MedAE</div>
                    <div className="font-bold text-navy-900 text-sm">
                      {analytics.medae_seconds != null ? `${analytics.medae_seconds}s` : '--'}
                    </div>
                  </div>
                  <div className="bg-white rounded-lg p-2.5 border border-slate-200">
                    <div className="text-[10px] text-slate-500">Trips</div>
                    <div className="font-bold text-navy-900 text-sm">{analytics.trips_evaluated}</div>
                  </div>
                </div>
              </div>
            )}
          </div>
        ) : (
          <p className="text-sm text-slate-500">Select an active bus to view upcoming stop ETAs.</p>
        )}
      </div>
    </div>
  );
};
