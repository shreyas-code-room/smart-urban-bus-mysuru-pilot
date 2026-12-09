import React, { useEffect, useState } from 'react';
import { MapPin, Route as RouteIcon, Search } from 'lucide-react';
import { api } from '../../services/api';
import { BusStop, RouteItem } from '../../types';
import { MysuruMap } from '../../components/MysuruMap';
import { DataSourceBadge } from '../../components/DataSourceBadge';
import { PageHeader } from '../../components/PageHeader';

export const RoutesPage: React.FC = () => {
  const [routes, setRoutes] = useState<RouteItem[]>([]);
  const [stops, setStops] = useState<BusStop[]>([]);
  const [search, setSearch] = useState('');
  const [selectedRoute, setSelectedRoute] = useState<RouteItem | null>(null);

  useEffect(() => {
    api.getRoutes(search).then((r) => {
      setRoutes(r);
      if (!selectedRoute && r.length > 0) setSelectedRoute(r[0]);
    });
    api.getStops(search).then(setStops).catch(() => {});
  }, [search]);

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8 space-y-6">
      <PageHeader
        eyebrow="Corridor Directory"
        title="Mysuru Demonstration Routes & Bus Stops"
        description="Curated pilot corridors anchored to verified OpenStreetMap and OSRM road geometry."
        rightSlot={
          <div className="relative w-full sm:w-80">
            <Search className="w-4 h-4 text-slate-400 absolute left-3.5 top-1/2 -translate-y-1/2" />
            <input
              type="text"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search routes or stop names..."
              className="w-full pl-10 pr-4 py-2.5 text-sm border border-slate-200 rounded-xl bg-white shadow-sm focus:outline-none focus:ring-2 focus:ring-teal-500"
            />
          </div>
        }
      />

      <div className="grid lg:grid-cols-12 gap-6 items-start">
        {/* Route list */}
        <div className="lg:col-span-5 space-y-3.5">
          {routes.map((route) => {
            const isActive = selectedRoute?.id === route.id;
            return (
              <button
                key={route.id}
                type="button"
                onClick={() => setSelectedRoute(route)}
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
                    labelOverride="OSRM VERIFIED"
                  />
                </div>
                <div className="text-sm font-semibold text-slate-800 mt-2">{route.route_name}</div>
                <div className="mt-3 flex flex-wrap gap-3 text-xs text-slate-500 tabular-nums">
                  <span className="bg-slate-100 px-2.5 py-1 rounded-md font-medium text-slate-700">
                    {route.direction}
                  </span>
                  <span className="bg-slate-100 px-2.5 py-1 rounded-md font-medium text-slate-700">
                    {(route.total_distance / 1000).toFixed(2)} km
                  </span>
                  <span className="bg-slate-100 px-2.5 py-1 rounded-md font-medium text-slate-700">
                    {Math.round(route.estimated_duration / 60)} min baseline
                  </span>
                </div>
                <div className="mt-3 pt-2.5 border-t border-slate-100 text-xs text-teal-700 font-semibold">
                  Assigned Demo Buses:{' '}
                  {route.assigned_buses.length > 0 ? route.assigned_buses.join(', ') : 'None'}
                </div>
              </button>
            );
          })}
        </div>

        {/* Route Map & Connected Stop Timeline */}
        <div className="lg:col-span-7 space-y-6">
          <MysuruMap
            routes={routes}
            stops={stops}
            buses={[]}
            selectedRouteCode={selectedRoute?.route_code || null}
            heightClass="h-[380px]"
          />

          {selectedRoute && (
            <div className="bg-white rounded-2xl border border-slate-200/90 p-6 shadow-sm space-y-5">
              <div className="flex items-center justify-between border-b border-slate-100 pb-4">
                <div>
                  <h2 className="font-display text-lg font-bold text-navy-900">
                    Ordered Stop Timeline — {selectedRoute.route_code}
                  </h2>
                  <p className="text-xs text-slate-500 mt-0.5">{selectedRoute.route_name}</p>
                </div>
                <span className="px-3 py-1 rounded-full bg-navy-900/5 text-navy-900 text-xs font-bold">
                  {selectedRoute.stops.length} Stops
                </span>
              </div>

              <div className="relative pl-4 space-y-4">
                <div className="absolute left-[27px] top-3 bottom-3 w-0.5 bg-teal-200" />
                {selectedRoute.stops.map((st) => (
                  <div
                    key={st.id}
                    className="relative flex items-center justify-between gap-4 pl-8 py-2"
                  >
                    <span className="absolute left-0 w-6 h-6 rounded-full bg-navy-900 text-white text-xs font-bold flex items-center justify-center ring-4 ring-white shadow-sm">
                      {st.stop_sequence}
                    </span>
                    <div className="bg-slate-50 border border-slate-200/80 rounded-xl px-4 py-3 flex-1 flex items-center justify-between gap-4">
                      <div>
                        <div className="text-sm font-bold text-navy-900 flex items-center gap-1.5">
                          <MapPin className="w-3.5 h-3.5 text-teal-600 shrink-0" />
                          {st.stop_name}
                        </div>
                        <div className="text-xs text-slate-500 mt-0.5">
                          {st.stop_code} • {st.landmark || 'Mysuru Stop'} ({st.latitude.toFixed(4)},{' '}
                          {st.longitude.toFixed(4)})
                        </div>
                      </div>
                      <div className="text-right text-xs text-slate-600 shrink-0 tabular-nums">
                        <div className="font-bold text-navy-900">
                          {(st.distance_from_start_m / 1000).toFixed(2)} km
                        </div>
                        <div className="text-slate-400">Dwell {st.dwell_time_seconds}s</div>
                      </div>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
