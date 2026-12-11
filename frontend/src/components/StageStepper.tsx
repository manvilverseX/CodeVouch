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
            ? 'border-[#F5DABF] bg-[#6C151E] ring-1 ring-[#F5DABF]/35'
            : isError
              ? 'border-rose-300/35 bg-[#5E111B] hover:border-rose-300/60'
              : isCompleted
                ? 'border-emerald-400/30 bg-[#103A33]/75 hover:border-emerald-400/50'
                : isPending
                  ? 'border-amber-300/30 bg-[#5C2511]/60 hover:border-amber-300/50'
                  : 'border-[#F5DABF]/15 bg-[#560F16] hover:border-[#F5DABF]/30';

          const badgeStyle = isCurrent
            ? 'border-[#F5DABF] bg-[#F5DABF] text-[#4A0D15]'
            : isError
              ? 'border-rose-300/40 bg-[#460B12] text-rose-200'
              : isCompleted
                ? 'border-emerald-400/40 bg-[#08241E] text-emerald-200'
                : isPending
                  ? 'border-amber-300/40 bg-[#461B0C] text-amber-200'
                  : 'border-[#F5DABF]/20 bg-[#3D0910] text-[#E6C6BF]';

          const statusPillStyle = isCurrent
            ? 'border-[#F5DABF]/35 bg-[#3D0910] text-[#F5DABF]'
            : isError
              ? 'border-rose-300/35 bg-[#460B12] text-rose-200'
              : isCompleted
                ? 'border-emerald-400/35 bg-[#08241E] text-emerald-200'
                : isPending
                  ? 'border-amber-300/35 bg-[#461B0C] text-amber-200'
                  : 'border-[#F5DABF]/20 bg-[#3D0910] text-[#CFA69F]';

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
                    <span className="font-mono text-[11px] font-medium uppercase tracking-wider text-[#CFA69F]">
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
                    <h3 className="text-sm font-semibold text-[#FFF9F2]">
                      {stage.step}. {stage.title}
                    </h3>
                    {index < stages.length - 1 && (
                      <ChevronRight className="hidden h-4 w-4 shrink-0 text-[#C89D95]/60 md:block" />
                    )}
                  </div>
                  {stage.shortLabel && (
                    <p className="mt-0.5 text-xs text-[#DFBDBA]">{stage.shortLabel}</p>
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
