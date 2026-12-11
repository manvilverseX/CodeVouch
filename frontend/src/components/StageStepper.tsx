'use client';

import { AlertTriangle, Check, ChevronRight, CircleDot, Clock } from 'lucide-react';

export interface StageStepItem {
  step: number;
  title: string;
  shortLabel?: string;
  description?: string;
}

export interface StageStepperProps {
  stages: StageStepItem[];
  currentStage: number;
  completedStages?: number[];
  pendingStages?: number[];
  errorStages?: number[];
  stageStatusLabels?: Record<number, string>;
  onSelectStage?: (step: number) => void;
}

/**
 * Light-enterprise 3-Stage Evidence Chain stepper reflecting actual backend
 * completion, pending/unconfirmed states, and mismatch/error states.
 */
export function StageStepper({
  stages,
  currentStage,
  completedStages = [],
  pendingStages = [],
  errorStages = [],
  stageStatusLabels,
  onSelectStage,
}: StageStepperProps) {
  return (
    <nav aria-label="Evidence Chain Stages" className="w-full">
      <ol className="grid grid-cols-1 gap-3 md:grid-cols-3">
        {stages.map((stage, index) => {
          const isCurrent = stage.step === currentStage;
          const isError = errorStages.includes(stage.step);
          const isCompleted = completedStages.includes(stage.step);
          const isPending = pendingStages.includes(stage.step);

          const defaultStatusLabel = isCurrent
            ? isError
              ? 'Active · Issue'
              : isCompleted
                ? 'Active · Ready'
                : isPending
                  ? 'Active · Pending'
                  : 'Current'
            : isError
              ? 'Attention'
              : isCompleted
                ? 'Completed'
                : isPending
                  ? 'Pending'
                  : 'Not Run';
          const statusLabel = stageStatusLabels?.[stage.step] ?? defaultStatusLabel;

          const cardStyle = isCurrent
            ? 'border-blue-500 bg-blue-50/50 ring-1 ring-blue-200'
            : isError
              ? 'border-rose-200 bg-rose-50/60 hover:border-rose-300'
              : isCompleted
                ? 'border-emerald-200 bg-emerald-50/50 hover:border-emerald-300'
                : isPending
                  ? 'border-amber-200 bg-amber-50/50 hover:border-amber-300'
                  : 'border-slate-200 bg-white hover:border-slate-300 hover:bg-slate-50/70';

          const badgeStyle = isCurrent
            ? 'border-blue-200 bg-blue-600 text-white'
            : isError
              ? 'border-rose-200 bg-rose-100 text-rose-700'
              : isCompleted
                ? 'border-emerald-200 bg-emerald-100 text-emerald-700'
                : isPending
                  ? 'border-amber-200 bg-amber-100 text-amber-700'
                  : 'border-slate-200 bg-slate-100 text-slate-600';

          const statusPillStyle = isCurrent
            ? 'border-blue-200 bg-white text-blue-700'
            : isError
              ? 'border-rose-200 bg-white text-rose-700'
              : isCompleted
                ? 'border-emerald-200 bg-white text-emerald-700'
                : isPending
                  ? 'border-amber-200 bg-white text-amber-700'
                  : 'border-slate-200 bg-slate-50 text-slate-600';

          return (
            <li key={stage.step} className="relative flex items-stretch">
              <button
                type="button"
                onClick={() => onSelectStage?.(stage.step)}
                aria-current={isCurrent ? 'step' : undefined}
                className={`group flex w-full flex-col justify-between gap-2.5 rounded-xl border p-4 text-left shadow-sm transition ${cardStyle}`}
              >
                <div className="flex items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <span
                      className={`flex h-7 w-7 shrink-0 items-center justify-center rounded-full border text-xs font-semibold ${badgeStyle}`}
                    >
                      {isError && !isCurrent ? (
                        <AlertTriangle className="h-3.5 w-3.5" />
                      ) : isCompleted && !isCurrent ? (
                        <Check className="h-3.5 w-3.5" />
                      ) : isCurrent ? (
                        <CircleDot className="h-3.5 w-3.5" />
                      ) : isPending ? (
                        <Clock className="h-3.5 w-3.5" />
                      ) : (
                        stage.step
                      )}
                    </span>
                    <span className="font-mono text-[11px] font-medium uppercase tracking-wider text-slate-500">
                      Stage {stage.step}
                    </span>
                  </div>

                  <span
                    className={`rounded-full border px-2.5 py-0.5 text-[11px] font-medium ${statusPillStyle}`}
                  >
                    {statusLabel}
                  </span>
                </div>

                <div>
                  <div className="flex items-center justify-between gap-2">
                    <h3 className="text-sm font-semibold text-slate-900">
                      {stage.step}. {stage.title}
                    </h3>
                    {index < stages.length - 1 && (
                      <ChevronRight className="hidden h-4 w-4 shrink-0 text-slate-300 md:block" />
                    )}
                  </div>
                  {stage.shortLabel && (
                    <p className="mt-0.5 text-xs text-slate-600">{stage.shortLabel}</p>
                  )}
                </div>
              </button>
            </li>
          );
        })}
      </ol>
    </nav>
  );
}

export default StageStepper;
