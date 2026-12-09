import React from 'react';

interface Props {
  eyebrow?: string;
  title: string;
  description: string;
  rightSlot?: React.ReactNode;
}

export const PageHeader: React.FC<Props> = ({
  eyebrow,
  title,
  description,
  rightSlot,
}) => {
  return (
    <div className="flex flex-col lg:flex-row lg:items-end justify-between gap-4 pb-6 border-b border-slate-200/80">
      <div className="space-y-1.5 max-w-3xl">
        {eyebrow && (
          <div className="text-[11px] font-bold uppercase tracking-widest text-teal-600">
            {eyebrow}
          </div>
        )}
        <h1 className="font-display text-2xl sm:text-3xl font-bold text-navy-900">
          {title}
        </h1>
        <p className="text-sm sm:text-base text-slate-600 leading-relaxed">
          {description}
        </p>
      </div>
      {rightSlot && <div className="flex flex-wrap items-center gap-3 shrink-0">{rightSlot}</div>}
    </div>
  );
};
