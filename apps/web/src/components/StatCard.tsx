import React from 'react';
import { LucideIcon } from 'lucide-react';

interface Props {
  label: string;
  value: string | number;
  hint?: string;
  icon?: LucideIcon;
  accent?: 'navy' | 'teal' | 'amber' | 'red' | 'emerald';
}

const ACCENT_MAP = {
  navy: 'bg-navy-900/5 text-navy-900 border-navy-900/10',
  teal: 'bg-teal-50 text-teal-600 border-teal-200/60',
  amber: 'bg-amber-50 text-amber-600 border-amber-200/60',
  red: 'bg-red-50 text-red-600 border-red-200/60',
  emerald: 'bg-emerald-50 text-emerald-600 border-emerald-200/60',
};

export const StatCard: React.FC<Props> = ({
  label,
  value,
  hint,
  icon: Icon,
  accent = 'teal',
}) => {
  return (
    <div className="bg-white rounded-2xl border border-slate-200/90 p-5 shadow-sm hover:shadow-md transition-shadow flex flex-col justify-between gap-3">
      <div className="flex items-center justify-between gap-2">
        <span className="text-xs font-semibold uppercase tracking-wider text-slate-500">
          {label}
        </span>
        {Icon && (
          <div className={`w-8 h-8 rounded-lg border flex items-center justify-center ${ACCENT_MAP[accent]}`}>
            <Icon className="w-4 h-4" />
          </div>
        )}
      </div>
      <div>
        <div className="font-display text-2xl sm:text-3xl font-bold text-navy-900 tabular-nums">
          {value}
        </div>
        {hint && <div className="text-xs text-slate-500 mt-1">{hint}</div>}
      </div>
    </div>
  );
};
