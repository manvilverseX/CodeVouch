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
}

/**
 * Light-enterprise status banner indicating workspace or run readiness.
 */
export function ReadyState({
  title = 'Workspace Ready',
  description = 'Bundled COBOL source loaded. Ready to create and execute a verification run.',
  badgeText = 'Ready',
}: ReadyStateProps) {
  return (
    <div
      role="status"
      className="flex flex-col gap-2 rounded-xl border border-teal-200 bg-teal-50/70 px-4 py-3 sm:flex-row sm:items-center sm:justify-between"
    >
      <div className="flex items-start gap-2.5">
        <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-teal-600" />
        <div>
          <p className="text-sm font-medium text-slate-900">{title}</p>
          <p className="text-xs text-slate-600">{description}</p>
        </div>
      </div>
      <span className="inline-flex w-fit shrink-0 items-center rounded-full border border-teal-200 bg-white px-2.5 py-0.5 font-mono text-[11px] font-medium text-teal-700">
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
 * Light-enterprise loading card for asynchronous API calls and pipeline runs.
 */
export function LoadingState({
  title = 'Executing verification pipeline…',
  description = 'Running COBOL analysis, Java translation, and sandbox behaviour comparison.',
}: LoadingStateProps) {
  return (
    <div
      role="status"
      aria-live="polite"
      className="flex min-h-[220px] flex-col items-center justify-center gap-3 rounded-xl border border-slate-200 bg-white p-8 text-center shadow-sm"
    >
      <div className="flex h-11 w-11 items-center justify-center rounded-full border border-blue-200 bg-blue-50 text-blue-600">
        <Loader2 className="h-5 w-5 animate-spin" />
      </div>
      <div className="space-y-1">
        <h3 className="text-sm font-semibold text-slate-900">{title}</h3>
        <p className="max-w-md text-xs text-slate-600">{description}</p>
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
 * Light-enterprise empty state when no run or stage evidence exists yet.
 */
export function EmptyState({
  title = 'No evidence available yet',
  description = 'Select VALENGN or INTCALC and start a verification run to inspect extracted rules, comparison evidence, and generated Java.',
  action,
}: EmptyStateProps) {
  return (
    <div className="flex min-h-[200px] flex-col items-center justify-center gap-4 rounded-xl border border-dashed border-slate-300 bg-white p-6 text-center">
      <div className="flex h-10 w-10 items-center justify-center rounded-full border border-slate-200 bg-slate-50 text-slate-500">
        <FileCode2 className="h-5 w-5" />
      </div>
      <div className="space-y-1">
        <h3 className="text-sm font-semibold text-slate-900">{title}</h3>
        <p className="max-w-md text-xs leading-relaxed text-slate-600">{description}</p>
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
 * Light-enterprise API error card preserving HTTP status and C9 ErrorEnvelope
 * or FastAPI validation details.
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
      className="flex flex-col gap-4 rounded-xl border border-rose-200 bg-rose-50/70 p-5 shadow-sm"
    >
      <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
        <div className="flex items-start gap-3">
          <div className="mt-0.5 flex h-9 w-9 shrink-0 items-center justify-center rounded-lg border border-rose-200 bg-white text-rose-600">
            <AlertTriangle className="h-4 w-4" />
          </div>
          <div className="space-y-1">
            <div className="flex flex-wrap items-center gap-2">
              <span className="rounded border border-rose-200 bg-white px-2 py-0.5 font-mono text-[11px] font-semibold text-rose-700">
                {typeof status === 'number' && status > 0 ? `HTTP ${status}` : 'NETWORK ERROR'}
              </span>
              <span className="font-mono text-xs font-semibold text-rose-900">{code}</span>
            </div>
            <p className="text-sm text-slate-800">{message}</p>
            <p className="text-xs text-slate-600">
              retryable: <span className="font-mono font-medium text-slate-800">{String(retryable)}</span> ·
              attempt: <span className="font-mono font-medium text-slate-800">{attempt}</span>
            </p>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {onRetry && (
            <button
              type="button"
              onClick={onRetry}
              className="inline-flex w-fit shrink-0 items-center gap-1.5 rounded-lg border border-blue-600 bg-blue-600 px-3 py-1.5 text-xs font-medium text-white shadow-sm transition hover:bg-blue-700"
            >
              <RefreshCw className="h-3.5 w-3.5" />
              {retryLabel}
            </button>
          )}
          {onReset && (
            <button
              type="button"
              onClick={onReset}
              className="inline-flex w-fit shrink-0 items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 transition hover:bg-slate-50"
            >
              <RotateCcw className="h-3.5 w-3.5" />
              {resetLabel}
            </button>
          )}
        </div>
      </div>

      <details className="rounded-lg border border-rose-200 bg-white p-3">
        <summary className="cursor-pointer font-mono text-[11px] font-medium uppercase tracking-wider text-slate-500">
          Backend Error Envelope Details
        </summary>
        <pre className="mt-2 overflow-x-auto font-mono text-xs text-rose-800">
          {JSON.stringify(payloadPreview, null, 2)}
        </pre>
      </details>
    </div>
  );
}
