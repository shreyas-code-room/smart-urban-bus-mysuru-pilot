import React from 'react';
import {
  BatteryCharging,
  Cpu,
  Eye,
  Monitor,
  Radio,
  ShieldAlert,
  TrafficCone,
} from 'lucide-react';
import { PageHeader } from '../../components/PageHeader';

const MODULES = [
  {
    icon: ShieldAlert,
    title: 'Automatic Emergency Braking System (AEBS)',
    category: 'ADAS • On-Board Safety',
    desc: 'Forward-collision radar and camera sensor fusion concept for urban bus braking assistance along dense Mysuru intersections.',
  },
  {
    icon: Eye,
    title: 'Driver Drowsiness & Attention Warning',
    category: 'ADAS • Driver Monitoring',
    desc: 'In-cabin optical fatigue and distraction monitoring to alert operators and central control during extended urban shifts.',
  },
  {
    icon: Cpu,
    title: 'Blind-Spot, Moving-Off & Lane-Departure Warnings',
    category: 'ADAS • Vulnerable Road User Protection',
    desc: 'Side/front proximity detection for two-wheelers and pedestrians at Mysuru bus bays and junctions.',
  },
  {
    icon: Radio,
    title: 'Vehicle-to-Infrastructure (V2I) & Roadside Units',
    category: 'Corridor Communication',
    desc: 'Short-range and cellular V2I links connecting buses to roadside communication units (RSUs) for signal status and corridor health.',
  },
  {
    icon: TrafficCone,
    title: 'Transit Signal Priority (TSP)',
    category: 'Central Traffic Control',
    desc: 'Adaptive green-extension or early-green signal requests for delayed pilot buses approaching signalized Mysuru corridors.',
  },
  {
    icon: Monitor,
    title: 'Smart Bus Stop Information Displays',
    category: 'Passenger Infrastructure',
    desc: 'Solar-ready e-ink / LED Passenger Information System (PIS) boards consuming the same backend ETA APIs.',
  },
  {
    icon: BatteryCharging,
    title: 'Dynamic & Opportunity EV Charging',
    category: 'Proposed Physical Subsystem',
    desc: 'Proposed opportunity/in-motion electric bus charging along dedicated corridors. Explicitly requires separate technical selection, civil integration, electrical infrastructure, and vendor pricing.',
  },
];

export const TechnologyPage: React.FC = () => {
  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8 space-y-8">
      <PageHeader
        eyebrow="Connected Corridor Vision"
        title="Technology & Smart Corridor Infrastructure"
        description="Extensible software architecture designed to integrate physical ADAS telemetry, V2I roadside units, Transit Signal Priority (TSP), and electric bus charging telemetry in future phases."
      />

      <div className="bg-amber-50 border border-amber-300/80 rounded-2xl p-5 text-sm text-amber-950 leading-relaxed shadow-sm">
        <strong>Simulated Concept & Future Hardware Disclaimer:</strong> The hardware
        technologies below represent the connected corridor architecture from the project
        concept notes. In this software MVP, these subsystems are{' '}
        <strong>informational / simulated concepts</strong> and are not physically wired to
        bus ADAS hardware, roadside units, traffic signal controllers, or EV chargers.
      </div>

      {/* Connected Corridor Architecture Schematic */}
      <div className="bg-navy-900 rounded-2xl p-6 sm:p-8 text-white border border-navy-800 shadow-sm space-y-4">
        <div className="flex items-center justify-between flex-wrap gap-2">
          <div>
            <div className="text-xs font-bold uppercase tracking-widest text-teal-400">
              System Concept Diagram
            </div>
            <h2 className="font-display text-lg font-bold mt-0.5">
              Smart Bus Corridor V2I & Control Loop
            </h2>
          </div>
          <span className="px-3 py-1 rounded-full text-xs font-semibold bg-amber-500/20 text-amber-300 border border-amber-400/30">
            Simulated Concept
          </span>
        </div>

        <div className="grid sm:grid-cols-2 lg:grid-cols-5 gap-3 pt-2">
          {[
            ['1. Smart Urban Bus', 'On-board GPS, ADAS sensors (AEBS, DMS, BSD) & V2I OBU'],
            ['2. Roadside Units (RSU)', 'Dedicated corridor wireless link & Transit Signal Priority'],
            ['3. Central Control', 'FastAPI backend, ETA engine & traffic incident management'],
            ['4. Smart Bus Stops', 'Live arrival PIS boards & opportunity EV charging bays'],
            ['5. Passenger Clients', 'Responsive website & Expo mobile push notifications'],
          ].map(([title, sub]) => (
            <div key={title} className="rounded-xl bg-navy-950/90 border border-navy-800 p-4 space-y-1.5">
              <div className="text-xs font-bold text-teal-400">{title}</div>
              <div className="text-xs text-slate-300 leading-relaxed">{sub}</div>
            </div>
          ))}
        </div>
      </div>

      <div className="grid md:grid-cols-2 lg:grid-cols-3 gap-6">
        {MODULES.map((m) => (
          <div
            key={m.title}
            className="bg-white rounded-2xl border border-slate-200/90 p-6 sm:p-7 shadow-sm hover:shadow-md transition-shadow flex flex-col justify-between space-y-5"
          >
            <div className="space-y-3.5">
              <div className="flex items-center justify-between gap-2">
                <div className="w-11 h-11 rounded-xl bg-navy-900 text-teal-400 flex items-center justify-center shadow-sm">
                  <m.icon className="w-5 h-5" />
                </div>
                <span className="px-2.5 py-1 rounded-full text-[11px] font-bold bg-amber-50 text-amber-800 border border-amber-200">
                  Simulated Concept
                </span>
              </div>
              <div className="text-[11px] font-bold uppercase tracking-wider text-teal-600">
                {m.category}
              </div>
              <h2 className="font-display font-bold text-lg text-navy-900">{m.title}</h2>
              <p className="text-sm text-slate-600 leading-relaxed">{m.desc}</p>
            </div>
            <div className="pt-4 border-t border-slate-100 flex items-center justify-between text-xs text-slate-500">
              <span>Integration Readiness</span>
              <span className="font-bold text-navy-900">API / Schema Ready</span>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
};
