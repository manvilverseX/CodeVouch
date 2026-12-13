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
  tone?: 'neutral' | 'success' | 'error';
}

/**
 * Burgundy & champagne status banner indicating workspace or run readiness.
 */
export function ReadyState({
  title = 'Workspace Ready',
  description = 'Bundled COBOL source loaded. Ready to create and execute a verification run.',
  badgeText = 'Ready',
  tone = 'neutral',
}: ReadyStateProps) {
  const toneClasses =
    tone === 'error'
      ? {
          container: 'border-rose-500/35 bg-rose-950/50',
          icon: 'text-rose-300',
          text: 'text-rose-100/80',
          badge: 'border-rose-400/35 bg-rose-950 text-rose-200',
        }
      : tone === 'success'
        ? {
            container: 'border-teal-500/35 bg-teal-950/40',
            icon: 'text-teal-300',
            text: 'text-teal-100/80',
            badge: 'border-teal-400/35 bg-teal-950 text-teal-200',
          }
        : {
            container: 'border-slate-700 bg-slate-900',
            icon: 'text-slate-400',
            text: 'text-slate-300',
            badge: 'border-slate-700 bg-slate-950 text-slate-300',
          };
  const StatusIcon = tone === 'error' ? AlertTriangle : tone === 'success' ? CheckCircle2 : FileCode2;

  return (
    <div
      role="status"
      className={`flex flex-col gap-2 rounded-xl border px-4 py-3 sm:flex-row sm:items-center sm:justify-between ${toneClasses.container}`}
    >
      <div className="flex items-start gap-2.5">
        <StatusIcon className={`mt-0.5 h-4 w-4 shrink-0 ${toneClasses.icon}`} />
        <div>
          <p className="text-sm font-medium text-slate-50">{title}</p>
          <p className={`text-xs ${toneClasses.text}`}>{description}</p>
        </div>
      </div>
      <span className={`inline-flex w-fit shrink-0 items-center rounded-full border px-2.5 py-0.5 font-mono text-[11px] font-medium ${toneClasses.badge}`}>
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
 * Loading card styled for the burgundy enterprise theme.
 */
export function LoadingState({
  title = 'Executing verification pipeline…',
  description = 'Running COBOL analysis, Java translation, and sandbox behaviour comparison.',
}: LoadingStateProps) {
  return (
    <div
      role="status"
      aria-live="polite"
      className="flex min-h-[210px] flex-col items-center justify-center gap-3 rounded-2xl border border-[#F5DABF]/15 bg-[#560F16] p-8 text-center shadow-lg shadow-black/15"
    >
      <div className="flex h-11 w-11 items-center justify-center rounded-full border border-[#F5DABF]/30 bg-[#3D0910] text-[#F5DABF]">
        <Loader2 className="h-5 w-5 animate-spin" />
      </div>
      <div className="space-y-1">
        <h3 className="text-sm font-semibold text-[#FFF9F2]">{title}</h3>
        <p className="max-w-md text-xs text-[#DFBDBA]">{description}</p>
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
 * Empty state styled cleanly on deep burgundy surfaces.
 */
export function EmptyState({
  title = 'No evidence available yet',
  description = 'Select VALENGN or INTCALC and start a verification run to inspect extracted rules, comparison evidence, and generated Java.',
  action,
}: EmptyStateProps) {
  return (
    <div className="flex min-h-[200px] flex-col items-center justify-center gap-4 rounded-2xl border border-dashed border-[#F5DABF]/25 bg-[#560F16]/70 p-6 text-center">
      <div className="flex h-10 w-10 items-center justify-center rounded-full border border-[#F5DABF]/25 bg-[#3D0910] text-[#F5DABF]">
        <FileCode2 className="h-5 w-5" />
      </div>
      <div className="space-y-1">
        <h3 className="text-sm font-semibold text-[#FFF9F2]">{title}</h3>
        <p className="max-w-md text-xs leading-relaxed text-[#DFBDBA]">{description}</p>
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
      className="flex flex-col gap-4 rounded-2xl border border-rose-300/35 bg-[#3D0910] p-5 shadow-lg shadow-black/20"
    >
      <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
        <div className="flex items-start gap-3">
          <div className="mt-0.5 flex h-9 w-9 shrink-0 items-center justify-center rounded-lg border border-rose-300/30 bg-[#5B141D] text-rose-200">
            <AlertTriangle className="h-4 w-4" />
          </div>
          <div className="space-y-1">
            <div className="flex flex-wrap items-center gap-2">
              <span className="rounded border border-rose-300/35 bg-[#5B141D] px-2 py-0.5 font-mono text-[11px] font-semibold text-rose-100">
                {typeof status === 'number' && status > 0 ? `HTTP ${status}` : 'NETWORK ERROR'}
              </span>
              <span className="font-mono text-xs font-semibold text-rose-200">{code}</span>
            </div>
            <p className="text-sm text-[#FFF9F2]">{message}</p>
            <p className="text-xs text-[#DFBDBA]">
              retryable: <span className="font-mono font-medium text-[#FFF9F2]">{String(retryable)}</span> ·
              attempt: <span className="font-mono font-medium text-[#FFF9F2]">{attempt}</span>
            </p>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {onRetry && (
            <button
              type="button"
              onClick={onRetry}
              className="inline-flex w-fit shrink-0 items-center gap-1.5 rounded-lg bg-[#F5DABF] px-3 py-1.5 text-xs font-semibold text-[#4A0D15] shadow-sm transition hover:bg-[#FFEBD6]"
            >
              <RefreshCw className="h-3.5 w-3.5" />
              {retryLabel}
            </button>
          )}
          {onReset && (
            <button
              type="button"
              onClick={onReset}
              className="inline-flex w-fit shrink-0 items-center gap-1.5 rounded-lg border border-[#F5DABF]/25 bg-[#560F16] px-3 py-1.5 text-xs font-medium text-[#FFF9F2] transition hover:bg-[#6A1923]"
            >
              <RotateCcw className="h-3.5 w-3.5" />
              {resetLabel}
            </button>
          )}
        </div>
      </div>

      <details className="rounded-xl border border-[#F5DABF]/15 bg-[#2B060B] p-3">
        <summary className="cursor-pointer font-mono text-[11px] font-medium uppercase tracking-wider text-[#CFA69F]">
          Backend Error Envelope Details
        </summary>
        <pre className="mt-2 overflow-x-auto font-mono text-xs text-rose-200">
          {JSON.stringify(payloadPreview, null, 2)}
        </pre>
      </details>
    </div>
  );
}
