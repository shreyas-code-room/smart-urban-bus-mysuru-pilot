import React from 'react';

interface Props {
  sourceType?: string;
  simulationFlag?: boolean;
  labelOverride?: string;
}

export const DataSourceBadge: React.FC<Props> = ({
  sourceType = 'SIMULATED_GPS',
  simulationFlag = true,
  labelOverride,
}) => {
  let label = labelOverride || 'SIMULATED DATA';
  let styles = 'bg-amber-50 text-amber-800 border-amber-200';
  let dot = 'bg-amber-500';

  if (!simulationFlag && sourceType === 'OFFICIAL_TRANSIT') {
    label = labelOverride || 'LIVE DATA';
    styles = 'bg-emerald-50 text-emerald-800 border-emerald-200';
    dot = 'bg-emerald-500';
  } else if (sourceType === 'OSM') {
    label = labelOverride || 'OSM VERIFIED';
    styles = 'bg-sky-50 text-sky-800 border-sky-200';
    dot = 'bg-sky-500';
  } else if (sourceType === 'EXTERNAL_TRAFFIC_API') {
    label = labelOverride || 'EXTERNAL DATA';
    styles = 'bg-indigo-50 text-indigo-800 border-indigo-200';
    dot = 'bg-indigo-500';
  } else if (sourceType === 'OPERATOR_REPORTED' && !simulationFlag) {
    label = labelOverride || 'MANUAL DATA';
    styles = 'bg-slate-100 text-slate-800 border-slate-300';
    dot = 'bg-slate-500';
  } else if (sourceType === 'MANUAL_DEMO_DATA') {
    label = labelOverride || 'DEMO ROUTE';
    styles = 'bg-amber-50 text-amber-800 border-amber-200';
    dot = 'bg-amber-500';
  }

  return (
    <span
      className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-[11px] font-semibold tracking-wide border whitespace-nowrap ${styles}`}
    >
      <span className={`w-1.5 h-1.5 rounded-full ${dot}`} />
      {label}
    </span>
  );
};
