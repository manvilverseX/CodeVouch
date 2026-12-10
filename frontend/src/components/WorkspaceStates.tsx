'use client';

import type { ReactNode } from 'react';
import { AlertTriangle, CheckCircle2, FileCode2, Loader2, RefreshCw, RotateCcw } from 'lucide-react';

export interface ReadyStateProps {
  title?: string;
  description?: string;
  badgeText?: string;
}

/**
 * Reusable Ready status banner indicating the workspace state.
 */
export function ReadyState({
  title = 'Workspace Ready',
  description = 'Bundled COBOL source loaded. Ready to create and execute a live backend run.',
  badgeText = 'Ready',
}: ReadyStateProps) {
  return (
    <div
      role="status"
      className="flex flex-col gap-2 rounded-xl border border-emerald-500/30 bg-emerald-500/10 px-4 py-3 sm:flex-row sm:items-center sm:justify-between"
    >
      <div className="flex items-start gap-2.5">
        <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-emerald-400" />
        <div>
          <p className="text-sm font-medium text-emerald-200">{title}</p>
          <p className="text-xs text-emerald-300/80">{description}</p>
        </div>
      </div>
      <span className="inline-flex w-fit shrink-0 items-center rounded-full border border-emerald-500/40 bg-slate-950/80 px-2.5 py-0.5 text-[11px] font-mono text-emerald-300">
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
 * Reusable Loading visual state for asynchronous API requests and stage execution.
 */
export function LoadingState({
  title = 'Executing backend pipeline…',
  description = 'Running COBOL analysis, Java translation, and sandbox verification.',
}: LoadingStateProps) {
  return (
    <div
      role="status"
      aria-live="polite"
      className="flex min-h-[260px] flex-col items-center justify-center gap-3 rounded-xl border border-slate-800 bg-slate-900/50 p-8 text-center"
    >
      <div className="flex h-11 w-11 items-center justify-center rounded-full border border-sky-500/30 bg-sky-500/10 text-sky-400">
        <Loader2 className="h-5 w-5 animate-spin" />
      </div>
      <div className="space-y-1">
        <h3 className="text-sm font-semibold text-slate-100">{title}</h3>
        <p className="max-w-md text-xs text-slate-400">{description}</p>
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
 * Reusable Empty visual state when no run or stage evidence is present yet.
 */
export function EmptyState({
  title = 'No evidence available yet',
  description = 'Select VALENGN or INTCALC and run the live pipeline to inspect extracted rules, parity evidence, and generated Java.',
  action,
}: EmptyStateProps) {
  return (
    <div className="flex min-h-[220px] flex-col items-center justify-center gap-4 rounded-xl border border-dashed border-slate-800 bg-slate-900/40 p-6 text-center">
      <div className="flex h-10 w-10 items-center justify-center rounded-full border border-slate-700 bg-slate-950 text-slate-400">
        <FileCode2 className="h-5 w-5" />
      </div>
      <div className="space-y-1">
        <h3 className="text-sm font-semibold text-slate-100">{title}</h3>
        <p className="max-w-md text-xs text-slate-400">{description}</p>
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
 * Reusable API Error visual state preserving HTTP status and backend C9
 * ErrorEnvelope or FastAPI validation details.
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
      className="flex flex-col gap-4 rounded-xl border border-rose-500/40 bg-rose-950/20 p-5"
    >
      <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
        <div className="flex items-start gap-3">
          <div className="mt-0.5 flex h-9 w-9 shrink-0 items-center justify-center rounded-lg border border-rose-500/40 bg-rose-500/10 text-rose-400">
            <AlertTriangle className="h-4 w-4" />
          </div>
          <div className="space-y-1">
            <div className="flex flex-wrap items-center gap-2">
              <span className="rounded border border-rose-500/40 bg-rose-500/15 px-2 py-0.5 font-mono text-[11px] font-semibold text-rose-300">
                {typeof status === 'number' && status > 0 ? `HTTP ${status}` : 'NETWORK ERROR'}
              </span>
              <span className="font-mono text-xs font-semibold text-rose-200">{code}</span>
            </div>
            <p className="text-sm text-slate-200">{message}</p>
            <p className="text-xs text-slate-400">
              retryable: <span className="font-mono text-slate-300">{String(retryable)}</span> ·
              attempt: <span className="font-mono text-slate-300">{attempt}</span>
            </p>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {onRetry && (
            <button
              type="button"
              onClick={onRetry}
              className="inline-flex w-fit shrink-0 items-center gap-1.5 rounded-md border border-sky-500/40 bg-sky-500/15 px-3 py-1.5 text-xs font-medium text-sky-200 transition hover:bg-sky-500/25"
            >
              <RefreshCw className="h-3.5 w-3.5" />
              {retryLabel}
            </button>
          )}
          {onReset && (
            <button
              type="button"
              onClick={onReset}
              className="inline-flex w-fit shrink-0 items-center gap-1.5 rounded-md border border-slate-700 bg-slate-900 px-3 py-1.5 text-xs font-medium text-slate-200 transition hover:border-slate-600 hover:bg-slate-800"
            >
              <RotateCcw className="h-3.5 w-3.5" />
              {resetLabel}
            </button>
          )}
        </div>
      </div>

      <div className="overflow-x-auto rounded-lg border border-slate-800 bg-slate-950 p-3">
        <div className="mb-1.5 text-[11px] font-mono uppercase tracking-wider text-slate-500">
          Backend Error Details
        </div>
        <pre className="font-mono text-xs text-rose-200">
          {JSON.stringify(payloadPreview, null, 2)}
        </pre>
      </div>
    </div>
  );
}
