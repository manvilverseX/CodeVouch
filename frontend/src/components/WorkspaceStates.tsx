'use client';

import type { ReactNode } from 'react';
import {
  AlertTriangle,
  CheckCircle2,
  FileCode2,
  Loader2,
  RefreshCw,
  RotateCcw,
} from 'lucide-react';

export interface ReadyStateProps {
  title?: string;
  description?: string;
  badgeText?: string;
  /** `attention` for a run that has not completed, so it never reads as a success. */
  tone?: 'ok' | 'attention';
}

/**
 * Status banner indicating workspace or run readiness.
 */
export function ReadyState({
  title = 'Workspace Ready',
  description = 'Bundled COBOL source loaded. Ready to create and execute a verification run.',
  badgeText = 'Ready',
  tone = 'ok',
}: ReadyStateProps) {
  const isOk = tone === 'ok';
  const Icon = isOk ? CheckCircle2 : AlertTriangle;
  return (
    <div
      role="status"
      className={`flex flex-col gap-2 rounded-xl border px-4 py-3 sm:flex-row sm:items-center sm:justify-between ${
        isOk ? 'border-phosphor/30 bg-ok-bg' : 'border-sodium/40 bg-warn-bg'
      }`}
    >
      <div className="flex items-start gap-2.5">
        <Icon className={`mt-0.5 h-4 w-4 shrink-0 ${isOk ? 'text-phosphor' : 'text-sodium'}`} />
        <div>
          <p className="text-sm font-medium text-bone">{title}</p>
          <p className="text-xs text-sand">{description}</p>
        </div>
      </div>
      <span
        className={`inline-flex w-fit shrink-0 items-center rounded-sm border px-2.5 py-0.5 font-mono text-[11px] font-medium ${
          isOk ? 'border-phosphor/35 text-phosphor' : 'border-sodium/45 text-sodium'
        }`}
      >
        {badgeText}
      </span>
    </div>
  );
}

export interface LoadingStateProps {
  title?: string;
  description?: string;
}

/**
 * Loading card styled for the console theme.
 */
export function LoadingState({
  title = 'Executing verification pipeline…',
  description = 'Running COBOL analysis, Java translation, and sandbox behaviour comparison.',
}: LoadingStateProps) {
  return (
    <div
      role="status"
      aria-live="polite"
      className="flex min-h-[210px] flex-col items-center justify-center gap-3 rounded-2xl border border-bone/15 bg-panel p-8 text-center shadow-lg shadow-black/15"
    >
      <div className="flex h-11 w-11 items-center justify-center rounded-sm border border-bone/30 bg-well text-phosphor">
        <Loader2 className="h-5 w-5 animate-spin" />
      </div>
      <div className="space-y-1">
        <h3 className="text-sm font-semibold text-bone">{title}</h3>
        <p className="max-w-md text-xs text-sand">{description}</p>
      </div>
    </div>
  );
}

export interface EmptyStateProps {
  title?: string;
  description?: string;
  action?: ReactNode;
}

/**
 * Empty state styled cleanly on console surfaces.
 */
export function EmptyState({
  title = 'No evidence available yet',
  description = 'Select VALENGN or INTCALC and start a verification run to inspect extracted rules, comparison evidence, and generated Java.',
  action,
}: EmptyStateProps) {
  return (
    <div className="flex min-h-[200px] flex-col items-center justify-center gap-4 rounded-2xl border border-dashed border-bone/25 bg-panel/70 p-6 text-center">
      <div className="flex h-10 w-10 items-center justify-center rounded-sm border border-bone/25 bg-well text-phosphor">
        <FileCode2 className="h-5 w-5" />
      </div>
      <div className="space-y-1">
        <h3 className="text-sm font-semibold text-bone">{title}</h3>
        <p className="max-w-md text-xs leading-relaxed text-sand">{description}</p>
      </div>
      {action && <div className="flex flex-wrap items-center justify-center gap-2">{action}</div>}
    </div>
  );
}

export interface InvalidInputStateProps {
  status?: number;
  code: string;
  message: string;
  retryable?: boolean;
  attempt?: number;
  rawDetail?: unknown;
  onRetry?: () => void;
  retryLabel?: string;
  onReset?: () => void;
  resetLabel?: string;
}

/**
 * API error alert card preserving HTTP status and C9 ErrorEnvelope details.
 */
export function InvalidInputState({
  status,
  code,
  message,
  retryable = false,
  attempt = 1,
  rawDetail,
  onRetry,
  retryLabel = 'Retry',
  onReset,
  resetLabel = 'Dismiss',
}: InvalidInputStateProps) {
  const payloadPreview =
    rawDetail !== undefined
      ? rawDetail
      : {
          error: {
            code,
            message,
            retryable,
            attempt,
          },
        };

  return (
    <div
      role="alert"
      className="flex flex-col gap-4 rounded-2xl border border-rose-300/35 bg-well p-5 shadow-lg shadow-black/20"
    >
      <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
        <div className="flex items-start gap-3">
          <div className="mt-0.5 flex h-9 w-9 shrink-0 items-center justify-center rounded-lg border border-rose-300/30 bg-err-bg text-rose-200">
            <AlertTriangle className="h-4 w-4" />
          </div>
          <div className="space-y-1">
            <div className="flex flex-wrap items-center gap-2">
              <span className="rounded border border-rose-300/35 bg-err-bg px-2 py-0.5 font-mono text-[11px] font-semibold text-rose-100">
                {typeof status === 'number' && status > 0 ? `HTTP ${status}` : 'NETWORK ERROR'}
              </span>
              <span className="font-mono text-xs font-semibold text-rose-200">{code}</span>
            </div>
            <p className="text-sm text-bone">{message}</p>
            <p className="text-xs text-sand">
              retryable: <span className="font-mono font-medium text-bone">{String(retryable)}</span> ·
              attempt: <span className="font-mono font-medium text-bone">{attempt}</span>
            </p>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {onRetry && (
            <button
              type="button"
              onClick={onRetry}
              className="inline-flex w-fit shrink-0 items-center gap-1.5 rounded-lg bg-bone px-3 py-1.5 text-xs font-semibold text-void shadow-sm transition hover:bg-white"
            >
              <RefreshCw className="h-3.5 w-3.5" />
              {retryLabel}
            </button>
          )}
          {onReset && (
            <button
              type="button"
              onClick={onReset}
              className="inline-flex w-fit shrink-0 items-center gap-1.5 rounded-lg border border-bone/25 bg-panel px-3 py-1.5 text-xs font-medium text-bone transition hover:bg-raised"
            >
              <RotateCcw className="h-3.5 w-3.5" />
              {resetLabel}
            </button>
          )}
        </div>
      </div>

      <details className="rounded-xl border border-bone/15 bg-well p-3">
        <summary className="cursor-pointer font-mono text-[11px] font-medium uppercase tracking-wider text-ash">
          Backend Error Envelope Details
        </summary>
        <pre className="mt-2 overflow-x-auto font-mono text-xs text-rose-200">
          {JSON.stringify(payloadPreview, null, 2)}
        </pre>
      </details>
    </div>
  );
}
