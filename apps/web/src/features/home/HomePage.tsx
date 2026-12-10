import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  Activity,
  ArrowRight,
  Bell,
  Brain,
  Bus,
  MapPin,
  Play,
  Route as RouteIcon,
  Shield,
  Smartphone,
  Zap,
} from 'lucide-react';
import { api } from '../../services/api';
import { LiveBus, RouteItem } from '../../types';
import { DataSourceBadge } from '../../components/DataSourceBadge';
import { StatCard } from '../../components/StatCard';

export const HomePage: React.FC = () => {
  const [buses, setBuses] = useState<LiveBus[]>([]);
  const [routes, setRoutes] = useState<RouteItem[]>([]);

  useEffect(() => {
    api.getBuses().then(setBuses).catch(() => {});
    api.getRoutes().then(setRoutes).catch(() => {});
  }, []);

  const activeDemoBuses = buses.filter((b) => b.operational_status === 'ACTIVE').length;
  const totalStops = routes.reduce((acc, r) => acc + r.stops.length, 0);

  return (
    <div className="space-y-16 pb-20">
      {/* Hero Section */}
      <section className="relative bg-navy-900 text-white border-b border-navy-800 overflow-hidden">
        <div
          className="absolute inset-0 opacity-[0.07]"
          style={{
            backgroundImage:
              'radial-gradient(circle at 20% 20%, #2dd4bf 1px, transparent 1px)',
            backgroundSize: '28px 28px',
          }}
        />
        <div className="relative max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-16 lg:py-24 grid lg:grid-cols-12 gap-12 items-center">
          <div className="lg:col-span-7 space-y-7">
            <div className="inline-flex items-center gap-2 px-3.5 py-1.5 rounded-full bg-teal-500/15 border border-teal-400/30 text-teal-300 text-xs font-semibold tracking-wide uppercase">
              <MapPin className="w-3.5 h-3.5" />
              Mysuru, Karnataka • Intelligent Public Transit Pilot
            </div>
            <h1 className="font-display text-3xl sm:text-5xl lg:text-[52px] font-bold tracking-tight leading-[1.12]">
              Intelligent Urban Mobility.{' '}
              <span className="text-teal-400">Connected. Predictable. Sustainable.</span>
            </h1>
            <p className="text-slate-300 text-base sm:text-lg max-w-2xl leading-relaxed">
              An intelligent public transportation platform connecting buses, passengers and
              traffic infrastructure through real-time tracking, traffic awareness and
              predictive arrival information.
            </p>
            <div className="flex flex-wrap items-center gap-4 pt-1">
              <Link
                to="/tracking"
                className="inline-flex items-center gap-2 px-6 py-3.5 rounded-xl bg-teal-500 hover:bg-teal-400 text-navy-950 font-bold text-sm shadow-lg shadow-teal-500/20 transition-all"
              >
                Open Live Mysuru Map
                <ArrowRight className="w-4 h-4" />
              </Link>
              <Link
                to="/demo"
                className="inline-flex items-center gap-2 px-6 py-3.5 rounded-xl bg-navy-800 hover:bg-navy-700 border border-navy-700 text-white font-semibold text-sm transition-colors"
              >
                <Play className="w-4 h-4 text-teal-400" />
                Conference Demo Mode
              </Link>
            </div>
          </div>

          {/* Connected Electric Bus & Live Fleet Preview Card */}
          <div className="lg:col-span-5 bg-navy-950/95 border border-navy-800 rounded-2xl p-6 sm:p-7 space-y-5 shadow-2xl">
            <div className="flex items-center justify-between gap-2">
              <div>
                <div className="text-xs font-bold uppercase tracking-wider text-teal-400">
                  Live Telemetry Preview
                </div>
                <div className="text-sm font-semibold text-white mt-0.5">
                  Mysuru Pilot Fleet
                </div>
              </div>
              <DataSourceBadge sourceType="SIMULATED_GPS" simulationFlag={true} labelOverride="SIMULATED DEMO" />
            </div>

            {/* Clean Electric Bus & V2I Vector Illustration */}
            <div className="rounded-xl bg-navy-900/90 border border-navy-800 p-4">
              <svg viewBox="0 0 360 96" className="w-full h-24" aria-label="Smart Electric Bus Corridor Schematic">
                {/* Road */}
                <line x1="8" y1="80" x2="352" y2="80" stroke="#334155" strokeWidth="3" strokeLinecap="round" />
                <line x1="16" y1="80" x2="344" y2="80" stroke="#0D9488" strokeWidth="1.5" strokeDasharray="8 8" />
                {/* Smart Stop */}
                <rect x="28" y="34" width="38" height="44" rx="5" fill="#1E467D" stroke="#2DD4BF" strokeWidth="1.5" />
                <circle cx="47" cy="46" r="5" fill="#2DD4BF" />
                <text x="47" y="66" textAnchor="middle" fill="#CBD5E1" fontSize="8" fontWeight="700">STOP</text>
                {/* V2I Signal waves */}
                <path d="M 162 28 Q 180 14 198 28" fill="none" stroke="#2DD4BF" strokeWidth="1.8" strokeLinecap="round" />
                <path d="M 170 34 Q 180 25 190 34" fill="none" stroke="#2DD4BF" strokeWidth="1.8" strokeLinecap="round" />
                {/* Electric Bus */}
                <rect x="115" y="40" width="130" height="36" rx="8" fill="#0D9488" />
                <rect x="124" y="46" width="24" height="14" rx="3" fill="#E0F2FE" />
                <rect x="153" y="46" width="24" height="14" rx="3" fill="#E0F2FE" />
                <rect x="182" y="46" width="24" height="14" rx="3" fill="#E0F2FE" />
                <rect x="212" y="46" width="24" height="18" rx="3" fill="#BAE6FD" />
                <circle cx="144" cy="77" r="7" fill="#0F172A" stroke="#CBD5E1" strokeWidth="2" />
                <circle cx="216" cy="77" r="7" fill="#0F172A" stroke="#CBD5E1" strokeWidth="2" />
                {/* Traffic Signal / RSU */}
                <rect x="304" y="24" width="16" height="54" rx="4" fill="#1E293B" stroke="#475569" strokeWidth="1.2" />
                <circle cx="312" cy="34" r="3.5" fill="#EF4444" />
                <circle cx="312" cy="44" r="3.5" fill="#F59E0B" />
                <circle cx="312" cy="54" r="3.5" fill="#10B981" />
              </svg>
            </div>

            <div className="space-y-2.5">
              {buses.slice(0, 3).map((b) => (
                <div
                  key={b.bus_code}
                  className="flex items-center justify-between px-3.5 py-2.5 rounded-xl bg-navy-900 border border-navy-800 text-xs"
                >
                  <div className="flex items-center gap-2.5">
                    <span className="font-display font-bold text-white text-sm">{b.bus_code}</span>
                    <span className="text-slate-400">{b.route_code || 'Unassigned'}</span>
                  </div>
                  <div className="flex items-center gap-3 tabular-nums">
                    <span className="text-slate-300 font-medium">{b.current_speed.toFixed(0)} km/h</span>
                    <span
                      className={`px-2.5 py-0.5 rounded-full font-semibold ${
                        b.traffic_status === 'NORMAL'
                          ? 'bg-emerald-500/20 text-emerald-300'
                          : 'bg-amber-500/20 text-amber-300'
                      }`}
                    >
                      {b.traffic_status}
                    </span>
                  </div>
                </div>
              ))}
            </div>

            <p className="text-[11px] text-slate-400 border-t border-navy-800 pt-3 leading-relaxed">
              Demo fleet IDs (`MY-101`–`MY-105`) and traffic events are simulated on verified
              OpenStreetMap Mysuru roads.
            </p>
          </div>
        </div>
      </section>

      {/* Pilot KPI Summary Strip */}
      <section className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 -mt-8 relative z-10">
        <div className="grid grid-cols-2 lg:grid-cols-4 gap-4 sm:gap-5">
          <StatCard
            label="Demo Buses"
            value={`${activeDemoBuses || buses.length || 5} Active`}
            hint="Simulated GPS telemetry"
            icon={Bus}
            accent="teal"
          />
          <StatCard
            label="Pilot Corridors"
            value={routes.length || 3}
            hint="OSRM road-verified geometry"
            icon={RouteIcon}
            accent="navy"
          />
          <StatCard
            label="Configured Stops"
            value={totalStops || 15}
            hint="Mysuru key junctions"
            icon={MapPin}
            accent="emerald"
          />
          <StatCard
            label="Delay Threshold"
            value="5 min"
            hint="Automated passenger alerts"
            icon={Bell}
            accent="amber"
          />
        </div>
      </section>

      {/* Platform Demonstration Video */}
      <section className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
        <div className="bg-white rounded-2xl border border-slate-200/90 p-6 sm:p-8 shadow-sm space-y-5">
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
            <div>
              <div className="text-xs font-bold uppercase tracking-wider text-teal-600">
                Conference &amp; Client Walkthrough
              </div>
              <h2 className="font-display text-2xl font-bold text-navy-900 mt-1">
                Smart Urban Bus – Mysuru Pilot Demo Video
              </h2>
            </div>
            <a
              href="/demo-video.mp4"
              download="Smart_Urban_Bus_Mysuru_Pilot_Demo_v03.mp4"
              className="text-xs font-bold text-teal-700 hover:text-teal-800 underline"
            >
              Download MP4
            </a>
          </div>
          <div className="rounded-2xl overflow-hidden bg-navy-950 border border-slate-200 shadow-inner">
            <video
              controls
              playsInline
              preload="metadata"
              src="/demo-video.mp4"
              className="w-full max-h-[520px] aspect-video"
            >
              Your browser does not support HTML5 video playback.
            </video>
          </div>
        </div>
      </section>

      {/* Core Platform Capabilities */}
      <section className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 space-y-8">
        <div className="max-w-2xl space-y-2">
          <div className="text-xs font-bold uppercase tracking-widest text-teal-600">
            Platform Architecture
          </div>
          <h2 className="font-display text-2xl sm:text-3xl font-bold text-navy-900">
            End-to-End Connected Transit Capabilities
          </h2>
          <p className="text-slate-600 text-sm sm:text-base leading-relaxed">
            Built to operate seamlessly with simulated telemetry today and transition directly
            to physical AVL/GPS hardware and verified live traffic feeds tomorrow.
          </p>
        </div>

        <div className="grid md:grid-cols-2 lg:grid-cols-3 gap-6">
          {[
            {
              icon: MapPin,
              title: 'Real Mysuru OSM Geometry',
              desc: 'Routes MY-R01, MY-R02, and MY-R03 follow verified OSRM/OpenStreetMap road geometry across City Bus Stand, Hebbal, Vijayanagar, and Infosys Campus.',
            },
            {
              icon: Activity,
              title: 'Traffic-Aware Simulation',
              desc: 'Segment-level congestion (Moderate, Heavy, Blocked, Recovery) slows only intersecting buses and streams live updates over WebSockets.',
            },
            {
              icon: Brain,
              title: 'Predictive ETA Engine',
              desc: 'Compares baseline schedule against traffic-adjusted arrival times with transparent MAE, MedAE, and RMSE benchmarking.',
            },
            {
              icon: Bell,
              title: 'Targeted Passenger Alerts',
              desc: 'Detects delays above threshold, prevents duplicate spam via cooldowns, and delivers Firebase Cloud Messaging pushes.',
            },
            {
              icon: Smartphone,
              title: 'React Native Passenger App',
              desc: 'Android-ready Expo mobile app sharing the exact same FastAPI backend, stops search, favourites, and live bus tracking.',
            },
            {
              icon: Shield,
              title: 'ADAS, V2I & EV Vision',
              desc: 'Extensible conceptual foundation for AEBS, Transit Signal Priority (TSP), smart bus stops, and proposed opportunity EV charging.',
            },
          ].map((card) => (
            <div
              key={card.title}
              className="bg-white rounded-2xl border border-slate-200/90 p-6 sm:p-7 shadow-sm hover:shadow-md transition-all space-y-4"
            >
              <div className="w-11 h-11 rounded-xl bg-teal-50 border border-teal-100 text-teal-600 flex items-center justify-center">
                <card.icon className="w-5 h-5" />
              </div>
              <div className="space-y-2">
                <h3 className="font-display font-bold text-lg text-navy-900">{card.title}</h3>
                <p className="text-sm text-slate-600 leading-relaxed">{card.desc}</p>
              </div>
            </div>
          ))}
        </div>
      </section>

      {/* Corridors & Operator Spotlight */}
      <section className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 grid lg:grid-cols-2 gap-8">
        <div className="bg-white rounded-2xl border border-slate-200/90 p-6 sm:p-8 shadow-sm flex flex-col justify-between space-y-6">
          <div className="space-y-4">
            <div className="inline-flex items-center gap-2 text-teal-600 font-bold text-xs uppercase tracking-wider">
              <RouteIcon className="w-4 h-4" />
              Curated Pilot Corridors
            </div>
            <h3 className="font-display text-2xl font-bold text-navy-900">
              Mysuru Demonstration Routes
            </h3>
            <div className="divide-y divide-slate-100">
              {routes.map((r) => (
                <div key={r.id} className="py-3.5 flex items-center justify-between gap-4">
                  <div className="space-y-0.5">
                    <div className="font-semibold text-navy-900 text-sm">
                      {r.route_code} — {r.route_name}
                    </div>
                    <div className="text-xs text-slate-500 tabular-nums">
                      {(r.total_distance / 1000).toFixed(2)} km • {r.stops.length} stops •{' '}
                      {Math.round(r.estimated_duration / 60)} min baseline
                    </div>
                  </div>
                  <DataSourceBadge sourceType={r.source_type} simulationFlag={true} labelOverride="OSM GEOMETRY" />
                </div>
              ))}
            </div>
          </div>
          <Link
            to="/routes"
            className="inline-flex items-center gap-1.5 text-sm font-bold text-teal-600 hover:text-teal-700"
          >
            Inspect all routes and stops <ArrowRight className="w-4 h-4" />
          </Link>
        </div>

        <div className="bg-navy-900 text-white rounded-2xl p-6 sm:p-8 shadow-sm flex flex-col justify-between space-y-6 border border-navy-800">
          <div className="space-y-4">
            <div className="inline-flex items-center gap-2 text-teal-400 text-xs font-bold uppercase tracking-wider">
              <Zap className="w-4 h-4" />
              Central Control & Conference Mode
            </div>
            <h3 className="font-display text-2xl font-bold">
              Operator Control + Passenger Mobile Experience
            </h3>
            <p className="text-sm sm:text-base text-slate-300 leading-relaxed">
              Trigger traffic congestion or road blockages from the Operator Console or
              Conference Demo page and watch ETAs recalculate and passenger alerts dispatch
              across web and mobile simultaneously.
            </p>
          </div>
          <div className="flex flex-wrap gap-3 pt-2">
            <Link
              to="/operator"
              className="px-5 py-3 rounded-xl bg-teal-500 hover:bg-teal-400 text-navy-950 text-sm font-bold transition-colors"
            >
              Open Operator Dashboard
            </Link>
            <Link
              to="/technology"
              className="px-5 py-3 rounded-xl bg-navy-800 hover:bg-navy-700 border border-navy-700 text-slate-100 text-sm font-semibold transition-colors"
            >
              View ITS & EV Vision
            </Link>
          </div>
        </div>
      </section>
    </div>
  );
};
