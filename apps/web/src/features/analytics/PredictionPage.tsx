import React, { useEffect, useState } from 'react';
import { BarChart3, Brain, Clock, Gauge, Layers, TrendingUp } from 'lucide-react';
import { api } from '../../services/api';
import { BusEtaSummary, LiveBus } from '../../types';
import { PageHeader } from '../../components/PageHeader';
import { StatCard } from '../../components/StatCard';

export const PredictionPage: React.FC = () => {
  const [buses, setBuses] = useState<LiveBus[]>([]);
  const [selectedBusCode, setSelectedBusCode] = useState<string>('MY-102');
  const [busEta, setBusEta] = useState<BusEtaSummary | null>(null);
  const [analytics, setAnalytics] = useState<any>(null);

  useEffect(() => {
    api.getBuses().then((list) => {
      setBuses(list);
      if (list.length > 0 && !list.some((b) => b.bus_code === selectedBusCode)) {
        setSelectedBusCode(list[0].bus_code);
      }
    });
    api.getPredictionAnalytics().then(setAnalytics).catch(() => {});
  }, []);

  useEffect(() => {
    if (!selectedBusCode) return;
    api.getBusEta(selectedBusCode).then(setBusEta).catch(() => {});
  }, [selectedBusCode]);

  const maxEtaSec = Math.max(
    60,
    ...(busEta?.stops.map((s) => Math.max(s.eta_seconds, s.reference_eta_seconds)) || [60])
  );

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8 space-y-8">
      <PageHeader
        eyebrow="Arrival Time Intelligence"
        title="AI & Traffic-Adjusted ETA Prediction"
        description="Compares reference baseline arrival against traffic-adjusted predictions and transparent offline ML benchmarks."
        rightSlot={
          <select
            aria-label="Select bus for ETA breakdown"
            value={selectedBusCode}
            onChange={(e) => setSelectedBusCode(e.target.value)}
            className="px-4 py-2.5 text-sm border border-slate-200 rounded-xl bg-white font-semibold text-navy-900 shadow-sm focus:outline-none focus:ring-2 focus:ring-teal-500"
          >
            {buses.map((b) => (
              <option key={b.bus_code} value={b.bus_code}>
                {b.bus_code} ({b.route_code || 'Unassigned'})
              </option>
            ))}
          </select>
        }
      />

      {/* Visual Baseline vs Traffic-Adjusted ETA Comparison + Table */}
      {busEta && (
        <div className="grid lg:grid-cols-12 gap-6 items-start">
          <div className="lg:col-span-5 bg-white rounded-2xl border border-slate-200/90 p-6 shadow-sm space-y-5">
            <div className="flex items-center justify-between gap-2 border-b border-slate-100 pb-4">
              <div>
                <h2 className="font-display text-lg font-bold text-navy-900">
                  Baseline vs Traffic ETA
                </h2>
                <p className="text-xs text-slate-500">
                  {busEta.bus_code} • {busEta.route_code}
                </p>
              </div>
              <span className="px-3 py-1 rounded-full bg-teal-50 text-teal-800 border border-teal-200 text-xs font-bold">
                {busEta.traffic_status}
              </span>
            </div>

            {busEta.stops.length === 0 ? (
              <p className="text-sm text-slate-500 py-6 text-center">
                Bus has reached the terminal stop.
              </p>
            ) : (
              <div className="space-y-4">
                {busEta.stops.map((st) => {
                  const refPct = Math.max(8, Math.round((st.reference_eta_seconds / maxEtaSec) * 100));
                  const predPct = Math.max(8, Math.round((st.eta_seconds / maxEtaSec) * 100));
                  return (
                    <div key={st.stop_id} className="space-y-1.5">
                      <div className="flex justify-between text-xs">
                        <span className="font-bold text-navy-900 truncate pr-2">
                          {st.stop_sequence}. {st.stop_name}
                        </span>
                        <span className="text-slate-600 tabular-nums shrink-0">
                          Ref {Math.max(1, Math.round(st.reference_eta_seconds / 60))}m vs{' '}
                          <strong className="text-teal-700">
                            {Math.max(1, Math.round(st.eta_seconds / 60))}m
                          </strong>
                        </span>
                      </div>
                      <div className="space-y-1">
                        <div className="h-2 bg-slate-100 rounded-full overflow-hidden">
                          <div
                            className="h-full bg-slate-400 rounded-full"
                            style={{ width: `${refPct}%` }}
                          />
                        </div>
                        <div className="h-2 bg-slate-100 rounded-full overflow-hidden">
                          <div
                            className={`h-full rounded-full ${
                              st.delay_seconds >= 300 ? 'bg-red-500' : 'bg-teal-600'
                            }`}
                            style={{ width: `${predPct}%` }}
                          />
                        </div>
                      </div>
                    </div>
                  );
                })}
                <div className="flex items-center gap-4 pt-2 border-t border-slate-100 text-[11px] text-slate-500">
                  <span className="inline-flex items-center gap-1.5">
                    <span className="w-2.5 h-2.5 rounded-full bg-slate-400" /> Reference ETA
                  </span>
                  <span className="inline-flex items-center gap-1.5">
                    <span className="w-2.5 h-2.5 rounded-full bg-teal-600" /> Traffic-Adjusted (Normal)
                  </span>
                  <span className="inline-flex items-center gap-1.5">
                    <span className="w-2.5 h-2.5 rounded-full bg-red-500" /> Delayed (&ge;5m)
                  </span>
                </div>
              </div>
            )}
          </div>

          <div className="lg:col-span-7 bg-white rounded-2xl border border-slate-200/90 p-6 shadow-sm space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-100 pb-4">
              <div className="flex items-center gap-2">
                <Clock className="w-5 h-5 text-teal-600" />
                <h2 className="font-display text-lg font-bold text-navy-900">
                  Upcoming Stop Schedule Breakdown
                </h2>
              </div>
              <span className="px-3 py-1 rounded-full bg-slate-100 text-xs font-semibold text-slate-700 tabular-nums">
                Current Speed: {busEta.current_speed_kmh.toFixed(1)} km/h
              </span>
            </div>

            <div className="overflow-x-auto">
              <table className="w-full text-sm text-left">
                <thead>
                  <tr className="border-b border-slate-200 text-[11px] uppercase tracking-wider text-slate-500">
                    <th className="py-3 pr-4">Seq</th>
                    <th className="py-3 pr-4">Stop Name</th>
                    <th className="py-3 pr-4">Distance</th>
                    <th className="py-3 pr-4">Reference</th>
                    <th className="py-3 pr-4">Predicted</th>
                    <th className="py-3 pr-4">Delay</th>
                    <th className="py-3">Method</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 tabular-nums">
                  {busEta.stops.map((st) => (
                    <tr key={st.stop_id} className="hover:bg-slate-50/80">
                      <td className="py-3.5 pr-4 font-bold text-navy-900">{st.stop_sequence}</td>
                      <td className="py-3.5 pr-4 font-semibold text-navy-900">{st.stop_name}</td>
                      <td className="py-3.5 pr-4 text-slate-600">
                        {(st.distance_remaining_m / 1000).toFixed(2)} km
                      </td>
                      <td className="py-3.5 pr-4 text-slate-600">
                        {Math.max(1, Math.round(st.reference_eta_seconds / 60))} min
                      </td>
                      <td className="py-3.5 pr-4 font-bold text-teal-700">
                        {Math.max(1, Math.round(st.eta_seconds / 60))} min
                      </td>
                      <td
                        className={`py-3.5 pr-4 font-bold ${
                          st.delay_seconds >= 300 ? 'text-red-600' : 'text-slate-700'
                        }`}
                      >
                        +{Math.round(st.delay_seconds / 60)} min
                      </td>
                      <td className="py-3.5 text-xs text-slate-500">{st.prediction_method}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      )}

      {/* Honest ML Evaluation Section */}
      {analytics && (
        <div className="space-y-6">
          <div className="bg-amber-50 border border-amber-200 rounded-2xl p-4 sm:p-5 text-xs sm:text-sm text-amber-950 leading-relaxed">
            <strong>Model Evaluation Transparency:</strong> {analytics.transparency_note}
          </div>

          <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-5">
            <StatCard
              label="Best Evaluated Model"
              value={analytics.model_version}
              hint={analytics.evaluation_period}
              icon={Brain}
              accent="navy"
            />
            <StatCard
              label="Mean Absolute Error"
              value={analytics.mae_seconds != null ? `${analytics.mae_seconds}s` : 'Pending'}
              hint="Synthetic pilot benchmark"
              icon={TrendingUp}
              accent="teal"
            />
            <StatCard
              label="Median Absolute Error"
              value={analytics.medae_seconds != null ? `${analytics.medae_seconds}s` : 'Pending'}
              hint="Time-ordered split"
              icon={Gauge}
              accent="emerald"
            />
            <StatCard
              label="Trips Evaluated"
              value={analytics.trips_evaluated}
              hint={`${analytics.predictions_recorded} live ETA snapshots`}
              icon={Layers}
              accent="amber"
            />
          </div>

          {analytics.ml_benchmarks && analytics.ml_benchmarks.length > 0 && (
            <div className="bg-white rounded-2xl border border-slate-200/90 p-6 shadow-sm space-y-4">
              <div className="flex items-center gap-2 border-b border-slate-100 pb-4">
                <BarChart3 className="w-5 h-5 text-teal-600" />
                <h3 className="font-display text-lg font-bold text-navy-900">
                  Regression Model Comparison (Time-Split Validation)
                </h3>
              </div>
              <div className="overflow-x-auto">
                <table className="w-full text-sm text-left">
                  <thead>
                    <tr className="border-b border-slate-200 text-xs uppercase text-slate-500">
                      <th className="py-3 pr-4">Model</th>
                      <th className="py-3 pr-4">MAE (s)</th>
                      <th className="py-3 pr-4">MedAE (s)</th>
                      <th className="py-3 pr-4">RMSE (s)</th>
                      <th className="py-3">Relative Error Visual</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100 tabular-nums">
                    {analytics.ml_benchmarks.map((m: any) => {
                      const barPct = Math.min(100, Math.round((m.rmse_seconds / 40) * 100));
                      return (
                        <tr key={m.model_name} className="hover:bg-slate-50/80">
                          <td className="py-3.5 pr-4 font-bold text-navy-900 flex items-center gap-2">
                            <Brain className="w-4 h-4 text-teal-600" />
                            {m.model_name}
                          </td>
                          <td className="py-3.5 pr-4 font-semibold">{m.mae_seconds}s</td>
                          <td className="py-3.5 pr-4">{m.medae_seconds}s</td>
                          <td className="py-3.5 pr-4">{m.rmse_seconds}s</td>
                          <td className="py-3.5 w-48">
                            <div className="h-2.5 bg-slate-100 rounded-full overflow-hidden">
                              <div
                                className="h-full bg-teal-600 rounded-full"
                                style={{ width: `${barPct}%` }}
                              />
                            </div>
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
};
