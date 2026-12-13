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
 * Burgundy-enterprise 3-Stage Evidence Chain stepper reflecting actual backend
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
            ? 'border-teal-400/70 bg-slate-800 ring-1 ring-teal-400/25 shadow-lg shadow-black/20'
            : isError
              ? 'border-rose-500/35 bg-slate-900 hover:border-rose-400/60'
              : isCompleted
                ? 'border-emerald-500/25 bg-slate-900 hover:border-emerald-400/50'
                : isPending
                  ? 'border-amber-400/30 bg-slate-900 hover:border-amber-300/50'
                  : 'border-slate-700 bg-slate-900 hover:border-slate-500';

          const badgeStyle = isCurrent
            ? 'border-teal-400 bg-teal-400 text-slate-950'
            : isError
              ? 'border-rose-400/40 bg-rose-950/60 text-rose-200'
              : isCompleted
                ? 'border-emerald-400/40 bg-emerald-950/60 text-emerald-200'
                : isPending
                  ? 'border-amber-400/40 bg-amber-950/60 text-amber-200'
                  : 'border-slate-700 bg-slate-950 text-slate-300';

          const statusPillStyle = isCurrent
            ? 'border-teal-400/40 bg-teal-950/70 text-teal-200'
            : isError
              ? 'border-rose-400/35 bg-rose-950/60 text-rose-200'
              : isCompleted
                ? 'border-emerald-400/35 bg-emerald-950/60 text-emerald-200'
                : isPending
                  ? 'border-amber-400/35 bg-amber-950/60 text-amber-200'
                  : 'border-slate-700 bg-slate-950 text-slate-400';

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
                    <span className="font-mono text-[11px] font-medium uppercase tracking-wider text-slate-400">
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
                    <h3 className="text-sm font-semibold text-slate-50">
                      {stage.step}. {stage.title}
                    </h3>
                    {index < stages.length - 1 && (
                      <ChevronRight className="hidden h-4 w-4 shrink-0 text-[#C89D95]/60 md:block" />
                    )}
                  </div>
                  {stage.shortLabel && (
                    <p className="mt-0.5 text-xs font-medium text-slate-300">{stage.shortLabel}</p>
                  )}
                  {stage.description && (
                    <p className="mt-2 text-xs leading-relaxed text-slate-400">{stage.description}</p>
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
