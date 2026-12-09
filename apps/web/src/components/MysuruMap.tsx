import React, { useEffect, useRef, useState } from 'react';
import maplibregl from 'maplibre-gl';
import { BusStop, LiveBus, RoadSegment, RouteItem, TrafficEvent } from '../types';

interface Props {
  routes: RouteItem[];
  stops: BusStop[];
  buses: LiveBus[];
  trafficEvents?: TrafficEvent[];
  segments?: RoadSegment[];
  selectedBusCode?: string | null;
  selectedRouteCode?: string | null;
  selectedStopId?: string | null;
  onSelectBus?: (bus: LiveBus) => void;
  onSelectStop?: (stop: BusStop) => void;
  heightClass?: string;
}

const ROUTE_COLORS: Record<string, string> = {
  'MY-R01': '#0D9488',
  'MY-R02': '#2563EB',
  'MY-R03': '#7C3AED',
};

const TRAFFIC_COLORS: Record<string, string> = {
  NORMAL: '#10B981',
  MODERATE: '#F59E0B',
  HEAVY: '#EF4444',
  BLOCKED: '#991B1B',
  RECOVERY: '#10B981',
};

export const MysuruMap: React.FC<Props> = ({
  routes,
  stops,
  buses,
  trafficEvents = [],
  selectedBusCode,
  selectedRouteCode,
  selectedStopId,
  onSelectBus,
  onSelectStop,
  heightClass = 'h-[580px]',
}) => {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const mapRef = useRef<maplibregl.Map | null>(null);
  const busMarkersRef = useRef<Map<string, maplibregl.Marker>>(new Map());
  const busPositionsRef = useRef<Map<string, [number, number]>>(new Map());
  const busAnimFramesRef = useRef<Map<string, number>>(new Map());
  const stopMarkersRef = useRef<Map<string, maplibregl.Marker>>(new Map());
  const [mapLoaded, setMapLoaded] = useState(false);

  useEffect(() => {
    if (!containerRef.current || mapRef.current) return;

    const map = new maplibregl.Map({
      container: containerRef.current,
      style: {
        version: 8,
        sources: {
          osm: {
            type: 'raster',
            tiles: [
              'https://tile.openstreetmap.org/{z}/{x}/{y}.png',
            ],
            tileSize: 256,
            attribution: '© OpenStreetMap contributors (ODbL)',
          },
        },
        layers: [
          {
            id: 'map-bg',
            type: 'background',
            paint: { 'background-color': '#eef2f6' },
          },
          {
            id: 'osm-tiles',
            type: 'raster',
            source: 'osm',
            minzoom: 0,
            maxzoom: 19,
            paint: { 'raster-opacity': 0.92 },
          },
        ],
      },
      center: [76.634, 12.328],
      zoom: 12.6,
    });

    map.addControl(new maplibregl.NavigationControl({ showCompass: true }), 'top-right');

    map.on('load', () => {
      map.addSource('routes-source', {
        type: 'geojson',
        data: { type: 'FeatureCollection', features: [] },
      });

      map.addLayer({
        id: 'routes-casing',
        type: 'line',
        source: 'routes-source',
        layout: { 'line-join': 'round', 'line-cap': 'round' },
        paint: {
          'line-color': '#ffffff',
          'line-width': ['case', ['==', ['get', 'selected'], true], 10, 7],
          'line-opacity': ['case', ['==', ['get', 'dimmed'], true], 0.35, 0.95],
        },
      });

      map.addLayer({
        id: 'routes-line',
        type: 'line',
        source: 'routes-source',
        layout: { 'line-join': 'round', 'line-cap': 'round' },
        paint: {
          'line-color': ['get', 'color'],
          'line-width': ['case', ['==', ['get', 'selected'], true], 6, 4.5],
          'line-opacity': ['case', ['==', ['get', 'dimmed'], true], 0.3, 0.96],
        },
      });

      map.addSource('traffic-source', {
        type: 'geojson',
        data: { type: 'FeatureCollection', features: [] },
      });

      map.addLayer({
        id: 'traffic-line',
        type: 'line',
        source: 'traffic-source',
        layout: { 'line-join': 'round', 'line-cap': 'round' },
        paint: {
          'line-color': ['get', 'color'],
          'line-width': 9,
          'line-opacity': 0.9,
          'line-dasharray': [2, 1.2],
        },
      });

      setMapLoaded(true);
    });

    mapRef.current = map;

    return () => {
      busMarkersRef.current.forEach((m) => m.remove());
      busMarkersRef.current.clear();
      stopMarkersRef.current.forEach((m) => m.remove());
      stopMarkersRef.current.clear();
      map.remove();
      mapRef.current = null;
      setMapLoaded(false);
    };
  }, []);

  // Draw & highlight route polylines whenever map is ready or routes/selection change
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !mapLoaded) return;
    const src = map.getSource('routes-source') as maplibregl.GeoJSONSource | undefined;
    if (!src) return;
    src.setData({
      type: 'FeatureCollection',
      features: routes.map((r) => ({
        type: 'Feature',
        properties: {
          route_code: r.route_code,
          color: ROUTE_COLORS[r.route_code] || '#0D9488',
          selected: selectedRouteCode === r.route_code,
          dimmed: Boolean(selectedRouteCode && selectedRouteCode !== r.route_code),
        },
        geometry: r.route_geojson,
      })),
    });

    if (selectedRouteCode) {
      const target = routes.find((r) => r.route_code === selectedRouteCode);
      const coords = target?.route_geojson?.coordinates;
      if (coords && coords.length > 1) {
        const bounds = new maplibregl.LngLatBounds(coords[0], coords[0]);
        coords.forEach((c) => bounds.extend(c));
        map.fitBounds(bounds, { padding: 55, duration: 500 });
      }
    }
  }, [mapLoaded, routes, selectedRouteCode]);

  // Draw active traffic overlays whenever map is ready or events update
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !mapLoaded) return;
    const src = map.getSource('traffic-source') as maplibregl.GeoJSONSource | undefined;
    if (!src) return;
    const active = trafficEvents.filter((e) => !e.ended_at && e.affected_geojson);
    src.setData({
      type: 'FeatureCollection',
      features: active.map((e) => ({
        type: 'Feature',
        properties: {
          id: e.id,
          severity: e.severity,
          color: TRAFFIC_COLORS[e.severity] || '#EF4444',
        },
        geometry: e.affected_geojson!,
      })),
    });
  }, [mapLoaded, trafficEvents]);

  // Stop markers
  useEffect(() => {
    const map = mapRef.current;
    if (!map) return;

    stopMarkersRef.current.forEach((m) => m.remove());
    stopMarkersRef.current.clear();

    stops.forEach((stop) => {
      const el = document.createElement('button');
      el.type = 'button';
      const isSelected = selectedStopId === stop.id;
      el.className = `w-3.5 h-3.5 rounded-full border-2 border-white shadow-md cursor-pointer transition-transform ${
        isSelected ? 'bg-amber-500 scale-125 ring-4 ring-amber-400/40' : 'bg-navy-900 hover:scale-125'
      }`;
      el.title = `${stop.stop_name} (${stop.stop_code})`;
      el.addEventListener('click', (e) => {
        e.stopPropagation();
        onSelectStop?.(stop);
      });

      const marker = new maplibregl.Marker({ element: el })
        .setLngLat([stop.longitude, stop.latitude])
        .addTo(map);
      stopMarkersRef.current.set(stop.id, marker);
    });
  }, [stops, selectedStopId, onSelectStop]);

  // Live moving bus markers driven strictly by backend coordinates
  useEffect(() => {
    const map = mapRef.current;
    if (!map) return;

    const activeCodes = new Set<string>();
    buses.forEach((bus) => {
      if (bus.latitude == null || bus.longitude == null) return;
      activeCodes.add(bus.bus_code);

      let marker = busMarkersRef.current.get(bus.bus_code);
      const isSelected = selectedBusCode === bus.bus_code;
      const bg = bus.is_stale
        ? 'bg-slate-600 border-slate-200'
        : bus.traffic_status === 'BLOCKED'
        ? 'bg-red-800 border-red-200'
        : bus.traffic_status === 'HEAVY'
        ? 'bg-red-600 border-red-100'
        : bus.traffic_status === 'MODERATE'
        ? 'bg-amber-500 border-amber-100'
        : 'bg-teal-600 border-white';

      const pillClass = `px-2.5 py-1 rounded-full text-[11px] font-bold text-white border-2 shadow-lg cursor-pointer flex items-center gap-1.5 transition-all ${bg} ${
        isSelected ? 'ring-4 ring-navy-900/35 scale-110' : 'hover:scale-105'
      }`;

      if (!marker) {
        const el = document.createElement('button');
        el.type = 'button';
        el.className = pillClass;
        el.innerHTML = `<span class="w-1.5 h-1.5 rounded-full bg-white/90"></span><span>${bus.bus_code}</span>`;
        el.addEventListener('click', (e) => {
          e.stopPropagation();
          onSelectBus?.(bus);
        });
        marker = new maplibregl.Marker({ element: el })
          .setLngLat([bus.longitude, bus.latitude])
          .addTo(map);
        busMarkersRef.current.set(bus.bus_code, marker);
        busPositionsRef.current.set(bus.bus_code, [bus.longitude, bus.latitude]);
      } else {
        const [startLng, startLat] = busPositionsRef.current.get(bus.bus_code) || [
          bus.longitude,
          bus.latitude,
        ];
        const targetLng = bus.longitude;
        const targetLat = bus.latitude;
        if (Math.abs(startLng - targetLng) > 1e-6 || Math.abs(startLat - targetLat) > 1e-6) {
          const prevFrame = busAnimFramesRef.current.get(bus.bus_code);
          if (prevFrame) window.cancelAnimationFrame(prevFrame);
          const startTime = performance.now();
          const durationMs = 1100;
          const m = marker;
          const busCode = bus.bus_code;
          const step = (now: number) => {
            const t = Math.min(1, (now - startTime) / durationMs);
            const eased = 1 - Math.pow(1 - t, 3);
            const nextLng = startLng + (targetLng - startLng) * eased;
            const nextLat = startLat + (targetLat - startLat) * eased;
            m.setLngLat([nextLng, nextLat]);
            busPositionsRef.current.set(busCode, [nextLng, nextLat]);
            if (t < 1) {
              busAnimFramesRef.current.set(busCode, window.requestAnimationFrame(step));
            } else {
              busAnimFramesRef.current.delete(busCode);
            }
          };
          busAnimFramesRef.current.set(busCode, window.requestAnimationFrame(step));
        } else {
          marker.setLngLat([targetLng, targetLat]);
          busPositionsRef.current.set(bus.bus_code, [targetLng, targetLat]);
        }
        marker.getElement().className = pillClass;
      }
    });

    busMarkersRef.current.forEach((marker, code) => {
      if (!activeCodes.has(code)) {
        marker.remove();
        busMarkersRef.current.delete(code);
      }
    });
  }, [buses, selectedBusCode, onSelectBus]);

  return (
    <div className={`relative w-full ${heightClass} rounded-2xl overflow-hidden border border-slate-200/90 bg-slate-100 shadow-sm`}>
      <div ref={containerRef} className="w-full h-full" />
      <div className="absolute bottom-3 left-3 z-10 bg-white/95 backdrop-blur-md px-3.5 py-2 rounded-xl border border-slate-200/90 shadow-md flex flex-wrap items-center gap-x-4 gap-y-1.5 text-[11px] font-medium text-slate-700">
        <span className="inline-flex items-center gap-1.5"><span className="w-2.5 h-2.5 rounded-full bg-teal-600" /> Normal</span>
        <span className="inline-flex items-center gap-1.5"><span className="w-2.5 h-2.5 rounded-full bg-amber-500" /> Moderate</span>
        <span className="inline-flex items-center gap-1.5"><span className="w-2.5 h-2.5 rounded-full bg-red-600" /> Heavy / Blocked</span>
        <span className="inline-flex items-center gap-1.5"><span className="w-2.5 h-2.5 rounded-full bg-slate-600" /> Stale GPS</span>
        <span className="inline-flex items-center gap-1.5"><span className="w-2.5 h-2.5 rounded-full bg-navy-900 border border-white shadow-sm" /> Bus Stop</span>
      </div>
    </div>
  );
};
