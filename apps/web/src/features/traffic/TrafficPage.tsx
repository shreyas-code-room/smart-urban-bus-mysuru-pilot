import React, { useEffect, useState } from 'react';
import { AlertOctagon, Radio, ShieldAlert } from 'lucide-react';
import { api } from '../../services/api';
import { BusStop, LiveBus, RoadSegment, RouteItem, TrafficEvent } from '../../types';
import { MysuruMap } from '../../components/MysuruMap';
import { DataSourceBadge } from '../../components/DataSourceBadge';
import { PageHeader } from '../../components/PageHeader';

export const TrafficPage: React.FC = () => {
  const [events, setEvents] = useState<TrafficEvent[]>([]);
  const [segments, setSegments] = useState<RoadSegment[]>([]);
  const [routes, setRoutes] = useState<RouteItem[]>([]);
  const [stops, setStops] = useState<BusStop[]>([]);
  const [buses, setBuses] = useState<LiveBus[]>([]);
  const [providerStatus, setProviderStatus] = useState<any>(null);
  const [severityFilter, setSeverityFilter] = useState<string>('ALL');

  useEffect(() => {
    Promise.all([
      api.getTrafficEvents(false),
      api.getSegments(),
      api.getRoutes(),
      api.getStops(),
      api.getBuses(),
      api.getTrafficProviderStatus(),
    ]).then(([ev, seg, r, s, b, p]) => {
      setEvents(ev);
      setSegments(seg);
      setRoutes(r);
      setStops(s);
      setBuses(b);
      setProviderStatus(p);
    });
  }, []);

  const filteredEvents = events.filter((e) =>
    severityFilter === 'ALL' ? true : e.severity === severityFilter
  );

  const severityStyle: Record<string, string> = {
    NORMAL: 'bg-emerald-50 text-emerald-700 border-emerald-200',
    MODERATE: 'bg-amber-50 text-amber-800 border-amber-200',
    HEAVY: 'bg-red-50 text-red-700 border-red-200',
    BLOCKED: 'bg-red-900 text-white border-red-900',
    RECOVERY: 'bg-teal-50 text-teal-800 border-teal-200',
  };

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8 space-y-6">
      <PageHeader
        eyebrow="Corridor Flow & Incidents"
        title="Mysuru Traffic Monitoring"
        description="Displays active traffic incidents, severity levels, impacted buses, and data source provenance."
        rightSlot={
          providerStatus && (
            <div className="inline-flex items-center gap-2 px-4 py-2.5 rounded-xl bg-white border border-slate-200 text-xs font-medium text-slate-700 shadow-sm">
              <Radio className="w-4 h-4 text-teal-600" />
              Feed:{' '}
              <strong className="text-navy-900">
                {providerStatus.fallback_mode
                  ? 'Local Simulation Fallback'
                  : providerStatus.active_provider}
              </strong>
            </div>
          )
        }
      />

      <MysuruMap
        routes={routes}
        stops={stops}
        buses={buses}
        trafficEvents={events}
        segments={segments}
        heightClass="h-[420px]"
      />

      <div className="bg-white rounded-2xl border border-slate-200/90 p-4 flex flex-wrap items-center justify-between gap-3 shadow-sm">
        <div className="flex flex-wrap gap-2">
          {['ALL', 'NORMAL', 'MODERATE', 'HEAVY', 'BLOCKED', 'RECOVERY'].map((sev) => (
            <button
              key={sev}
              type="button"
              onClick={() => setSeverityFilter(sev)}
              className={`px-3.5 py-2 rounded-xl text-xs font-semibold border transition-colors ${
                severityFilter === sev
                  ? 'bg-navy-900 text-white border-navy-900 shadow-sm'
                  : 'bg-slate-50 text-slate-700 border-slate-200 hover:bg-slate-100'
              }`}
            >
              {sev}
            </button>
          ))}
        </div>
        <div className="text-xs font-medium text-slate-500">
          {segments.length} Mysuru OSM/corridor road segments indexed
        </div>
      </div>

      <div className="grid md:grid-cols-2 gap-5">
        {filteredEvents.length === 0 ? (
          <div className="md:col-span-2 p-12 bg-white rounded-2xl border border-slate-200/90 text-center space-y-2 text-sm text-slate-500 shadow-sm">
            <ShieldAlert className="w-8 h-8 mx-auto text-teal-500" />
            <div className="font-semibold text-navy-900">Corridors Clear</div>
            <p className="text-xs">
              No traffic incidents matching filter &ldquo;{severityFilter}&rdquo;.
            </p>
          </div>
        ) : (
          filteredEvents.map((ev) => (
            <div
              key={ev.id}
              className="bg-white rounded-2xl border border-slate-200/90 p-6 shadow-sm space-y-4"
            >
              <div className="flex items-start justify-between gap-3">
                <div className="space-y-1">
                  <div className="flex items-center gap-2">
                    <AlertOctagon className="w-4 h-4 text-red-600 shrink-0" />
                    <span className="font-display font-bold text-base text-navy-900">
                      {ev.event_type}
                    </span>
                  </div>
                  <div className="text-xs text-slate-500">
                    {ev.road_name || ev.affected_segment_id || 'Mysuru Corridor'}
                  </div>
                </div>
                <span
                  className={`px-3 py-1 rounded-full text-xs font-bold border ${
                    severityStyle[ev.severity] || 'bg-slate-100 text-slate-700 border-slate-200'
                  }`}
                >
                  {ev.severity}
                </span>
              </div>

              <div className="flex flex-wrap items-center gap-2">
                <DataSourceBadge sourceType={ev.source_type} simulationFlag={ev.simulation_flag} />
                {ev.ended_at && (
                  <span className="px-2.5 py-1 rounded-full text-[11px] font-semibold bg-emerald-50 text-emerald-700 border border-emerald-200">
                    RESOLVED
                  </span>
                )}
              </div>

              {ev.notes && <p className="text-xs text-slate-600 leading-relaxed">{ev.notes}</p>}

              <div className="text-xs text-slate-500 pt-3 border-t border-slate-100 flex flex-wrap justify-between gap-2">
                <span>Started: {new Date(ev.started_at).toLocaleString()}</span>
                <span>
                  Impacted Buses:{' '}
                  <strong className="text-navy-900">
                    {ev.affected_buses.length > 0 ? ev.affected_buses.join(', ') : 'None'}
                  </strong>
                </span>
              </div>
            </div>
          ))
        )}
      </div>
    </div>
  );
};
