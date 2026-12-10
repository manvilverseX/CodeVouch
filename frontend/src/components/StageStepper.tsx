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
 * Reusable 3-Stage Evidence Chain stepper reflecting actual backend stage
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
            ? 'border-sky-500/60 bg-sky-500/10 ring-1 ring-sky-500/30'
            : isError
              ? 'border-rose-500/40 bg-rose-500/10 hover:border-rose-400/60'
              : isCompleted
                ? 'border-emerald-500/40 bg-emerald-500/10 hover:border-emerald-400/60'
                : isPending
                  ? 'border-amber-500/40 bg-amber-500/5 hover:border-amber-400/60'
                  : 'border-slate-800 bg-slate-900/60 hover:border-slate-700 hover:bg-slate-900';

          const badgeStyle = isCurrent
            ? 'border-sky-400/60 bg-sky-500/20 text-sky-300'
            : isError
              ? 'border-rose-400/50 bg-rose-500/20 text-rose-300'
              : isCompleted
                ? 'border-emerald-400/50 bg-emerald-500/20 text-emerald-300'
                : isPending
                  ? 'border-amber-400/50 bg-amber-500/15 text-amber-300'
                  : 'border-slate-700 bg-slate-950 text-slate-400';

          const statusPillStyle = isCurrent
            ? 'border-sky-500/40 bg-sky-500/15 text-sky-300'
            : isError
              ? 'border-rose-500/40 bg-rose-500/15 text-rose-300'
              : isCompleted
                ? 'border-emerald-500/40 bg-emerald-500/15 text-emerald-300'
                : isPending
                  ? 'border-amber-500/40 bg-amber-500/15 text-amber-300'
                  : 'border-slate-700 bg-slate-950 text-slate-400';

          return (
            <li key={stage.step} className="relative flex items-stretch">
              <button
                type="button"
                onClick={() => onSelectStage?.(stage.step)}
                aria-current={isCurrent ? 'step' : undefined}
                className={`group flex w-full flex-col justify-between gap-2.5 rounded-xl border p-4 text-left transition ${cardStyle}`}
              >
                <div className="flex items-center justify-between gap-2">
                  <div className="flex items-center gap-2.5">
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
                    <span className="text-xs font-mono uppercase tracking-wider text-slate-400">
                      Stage {stage.step}
                    </span>
                  </div>

                  <span
                    className={`rounded-full border px-2 py-0.5 text-[11px] font-medium ${statusPillStyle}`}
                  >
                    {statusLabel}
                  </span>
                </div>

                <div>
                  <div className="flex items-center justify-between gap-2">
                    <h2 className="text-sm font-semibold text-slate-100 group-hover:text-white">
                      {stage.step}. {stage.title}
                    </h2>
                    {index < stages.length - 1 && (
                      <ChevronRight className="hidden h-4 w-4 shrink-0 text-slate-600 md:block" />
                    )}
                  </div>
                  {stage.shortLabel && (
                    <p className="mt-0.5 text-xs text-slate-400">{stage.shortLabel}</p>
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
