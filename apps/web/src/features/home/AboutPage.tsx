import React from 'react';
import { Database, Globe2, ShieldCheck } from 'lucide-react';
import { PageHeader } from '../../components/PageHeader';

export const AboutPage: React.FC = () => {
  return (
    <div className="max-w-5xl mx-auto px-4 sm:px-6 lg:px-8 py-10 space-y-8">
      <PageHeader
        eyebrow="Project Mission & Transparency"
        title="About Smart Urban Bus – Mysuru Pilot"
        description="Demonstrating how an Indian Tier-2 smart city can build a unified, real-map public transit tracking, traffic-aware ETA prediction, operator control, and passenger notification ecosystem using open geographical data."
      />

      <div className="grid md:grid-cols-3 gap-6">
        <div className="bg-white rounded-2xl border border-slate-200/90 p-6 shadow-sm space-y-3">
          <div className="w-10 h-10 rounded-xl bg-teal-50 text-teal-600 flex items-center justify-center">
            <Globe2 className="w-5 h-5" />
          </div>
          <h2 className="font-display font-bold text-lg text-navy-900">OpenStreetMap & OSRM</h2>
          <p className="text-sm text-slate-600 leading-relaxed">
            Road segments, intersections, and corridor geometries are extracted from
            OpenStreetMap (© OpenStreetMap contributors, ODbL) and routed via OSRM.
          </p>
        </div>
        <div className="bg-white rounded-2xl border border-slate-200/90 p-6 shadow-sm space-y-3">
          <div className="w-10 h-10 rounded-xl bg-teal-50 text-teal-600 flex items-center justify-center">
            <Database className="w-5 h-5" />
          </div>
          <h2 className="font-display font-bold text-lg text-navy-900">Strict Data Provenance</h2>
          <p className="text-sm text-slate-600 leading-relaxed">
            Every bus, route, stop, and traffic incident explicitly declares its source
            (`SIMULATED_GPS`, `SIMULATED_TRAFFIC`, `OSM`, `OPERATOR_REPORTED`, or
            `EXTERNAL_TRAFFIC_API`).
          </p>
        </div>
        <div className="bg-white rounded-2xl border border-slate-200/90 p-6 shadow-sm space-y-3">
          <div className="w-10 h-10 rounded-xl bg-teal-50 text-teal-600 flex items-center justify-center">
            <ShieldCheck className="w-5 h-5" />
          </div>
          <h2 className="font-display font-bold text-lg text-navy-900">Audit & Non-Fabrication</h2>
          <p className="text-sm text-slate-600 leading-relaxed">
            Demo routes (`MY-R01`–`MY-R03`) and demo fleet IDs (`MY-101`–`MY-105`) are clearly
            marked as pilot demonstrations rather than official KSRTC live schedules.
          </p>
        </div>
      </div>
    </div>
  );
};
