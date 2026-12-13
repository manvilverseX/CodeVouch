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
 * 3-Stage Evidence Chain stepper reflecting actual backend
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
            ? 'border-bone bg-raised ring-1 ring-bone/35'
            : isError
              ? 'border-rose-300/35 bg-err-bg hover:border-rose-300/60'
              : isCompleted
                ? 'border-emerald-400/30 bg-ok-bg/75 hover:border-emerald-400/50'
                : isPending
                  ? 'border-amber-300/30 bg-warn-bg/60 hover:border-amber-300/50'
                  : 'border-bone/15 bg-panel hover:border-bone/30';

          const badgeStyle = isCurrent
            ? 'border-bone bg-bone text-void'
            : isError
              ? 'border-rose-300/40 bg-err-bg text-rose-200'
              : isCompleted
                ? 'border-emerald-400/40 bg-ok-bg text-emerald-200'
                : isPending
                  ? 'border-amber-300/40 bg-warn-bg text-amber-200'
                  : 'border-bone/20 bg-well text-sand';

          const statusPillStyle = isCurrent
            ? 'border-bone/35 bg-well text-phosphor'
            : isError
              ? 'border-rose-300/35 bg-err-bg text-rose-200'
              : isCompleted
                ? 'border-emerald-400/35 bg-ok-bg text-emerald-200'
                : isPending
                  ? 'border-amber-300/35 bg-warn-bg text-amber-200'
                  : 'border-bone/20 bg-well text-ash';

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
                      className={`flex h-7 w-7 shrink-0 items-center justify-center rounded-sm border text-xs font-semibold ${badgeStyle}`}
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
                    <span className="font-mono text-[11px] font-medium uppercase tracking-wider text-ash">
                      Stage {stage.step}
                    </span>
                  </div>

                  <span
                    className={`rounded-sm border px-2.5 py-0.5 text-[11px] font-medium ${statusPillStyle}`}
                  >
                    {statusLabel}
                  </span>
                </div>

                <div>
                  <div className="flex items-center justify-between gap-2">
                    <h3 className="text-sm font-semibold text-bone">
                      {stage.step}. {stage.title}
                    </h3>
                    {index < stages.length - 1 && (
                      <ChevronRight className="hidden h-4 w-4 shrink-0 text-ash/60 md:block" />
                    )}
                  </div>
                  {stage.shortLabel && (
                    <p className="mt-0.5 text-xs text-sand">{stage.shortLabel}</p>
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
