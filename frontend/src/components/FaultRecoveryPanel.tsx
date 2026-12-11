'use client';

import { useEffect, useState } from 'react';
import {
  AlertTriangle,
  Pause,
  Play,
  RefreshCw,
  ShieldAlert,
  Timer,
  Zap,
} from 'lucide-react';
import type { FaultMode } from '@/lib/api-types';

export interface FaultRecoveryPanelProps {
  selectedFaultMode: FaultMode | null;
  activeRunId: string | null;
  isBusy: boolean;
  isProbing: boolean;
  probeResult: unknown;
  retryableError: {
    status?: number;
    code: string;
    message: string;
    attempt: number;
    retryLabel: string;
  } | null;
  onSelectFaultMode: (mode: FaultMode | null) => void;
  onRunFaultProbe: () => void;
  onResumeRetry: () => void;
  onClearFaultAndResume: () => void;
}

const FAULT_OPTIONS: Array<{ value: FaultMode | ''; label: string; hint: string }> = [
  { value: '', label: 'None (Normal)', hint: 'No X-CodeVouch-Fault header sent' },
  { value: '429x3', label: '429x3 (Rate Limit)', hint: 'Simulates HTTP 429 rate-limit burst' },
  { value: '503x1', label: '503x1 (Unavailable)', hint: 'Simulates transient HTTP 503 failure' },
  { value: 'timeout', label: 'timeout (504)', hint: 'Simulates upstream Gemini timeout' },
  { value: 'bad_json', label: 'bad_json', hint: 'Simulates malformed model JSON payload' },
  {
    value: 'prompt_injection',
    label: 'prompt_injection',
    hint: 'Injects untrusted COBOL comment directive (logged in audit)',
  },
];

function computeBackoffSeconds(attempt: number): number {
  return Math.min(16, Math.max(2, 2 ** Math.max(0, attempt - 1)));
}

/**
 * Preserved C12 Fault-Trigger & Recovery controls in light-enterprise styling:
 * sends `X-CodeVouch-Fault` headers, triggers `POST /api/runs/{run_id}/fault-probe`,
 * and provides exponential backoff countdown + resumable recovery controls.
 */
export function FaultRecoveryPanel({
  selectedFaultMode,
  activeRunId,
  isBusy,
  isProbing,
  probeResult,
  retryableError,
  onSelectFaultMode,
  onRunFaultProbe,
  onResumeRetry,
  onClearFaultAndResume,
}: FaultRecoveryPanelProps) {
  const [autoCountdownEnabled, setAutoCountdownEnabled] = useState(true);
  const [secondsLeft, setSecondsLeft] = useState<number | null>(null);

  useEffect(() => {
    if (!retryableError) {
      setSecondsLeft(null);
      return;
    }
    setSecondsLeft(computeBackoffSeconds(retryableError.attempt));
  }, [retryableError?.code, retryableError?.attempt, retryableError?.message]);

  useEffect(() => {
    if (!retryableError || !autoCountdownEnabled || secondsLeft === null || isBusy) {
      return;
    }
    if (secondsLeft <= 0) {
      onResumeRetry();
      return;
    }
    const timer = window.setTimeout(() => {
      setSecondsLeft((prev) => (prev !== null ? Math.max(0, prev - 1) : null));
    }, 1000);
    return () => window.clearTimeout(timer);
  }, [retryableError, autoCountdownEnabled, secondsLeft, isBusy, onResumeRetry]);

  const activeHint =
    FAULT_OPTIONS.find((opt) => opt.value === (selectedFaultMode ?? ''))?.hint ?? '';

  const probeObj =
    probeResult && typeof probeResult === 'object'
      ? (probeResult as Record<string, unknown>)
      : null;

  return (
    <section
      aria-label="C12 Fault Injection & Recovery Controls"
      className="flex flex-col gap-3 rounded-xl border border-slate-200 bg-slate-50/70 p-4"
    >
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div className="space-y-0.5">
          <div className="flex flex-wrap items-center gap-2">
            <Zap className="h-4 w-4 text-amber-600" />
            <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-800">
              C12 Fault-Trigger &amp; Recovery
            </h3>
            {selectedFaultMode && (
              <span className="rounded-full border border-amber-200 bg-amber-50 px-2 py-0.5 font-mono text-[11px] font-medium text-amber-800">
                X-CodeVouch-Fault: {selectedFaultMode}
              </span>
            )}
          </div>
          <p className="text-xs text-slate-600">{activeHint}</p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <select
            aria-label="X-CodeVouch-Fault Header"
            disabled={isBusy || isProbing}
            value={selectedFaultMode ?? ''}
            onChange={(e) => {
              const val = e.target.value as FaultMode | '';
              onSelectFaultMode(val === '' ? null : val);
            }}
            className="rounded-lg border border-slate-200 bg-white px-3 py-1.5 font-mono text-xs text-slate-800 focus:border-blue-500 focus:outline-none disabled:opacity-50"
          >
            {FAULT_OPTIONS.map((option) => (
              <option key={option.value || 'none'} value={option.value}>
                {option.label}
              </option>
            ))}
          </select>

          <button
            type="button"
            disabled={isBusy || isProbing}
            onClick={onRunFaultProbe}
            className="inline-flex items-center gap-1.5 rounded-lg border border-amber-300 bg-amber-50 px-3 py-1.5 text-xs font-medium text-amber-800 transition hover:bg-amber-100 disabled:cursor-not-allowed disabled:opacity-50"
          >
            <Zap className="h-3.5 w-3.5" />
            {isProbing ? 'Probing…' : 'Probe Fault Recovery'}
          </button>
        </div>
      </div>

      {retryableError && (
        <div
          role="status"
          className="flex flex-col gap-3 rounded-xl border border-amber-200 bg-amber-50 p-3.5 sm:flex-row sm:items-center sm:justify-between"
        >
          <div className="flex items-start gap-2.5">
            <Timer className="mt-0.5 h-4 w-4 shrink-0 text-amber-600" />
            <div className="space-y-1 text-xs">
              <div className="flex flex-wrap items-center gap-2 font-mono">
                <span className="font-semibold text-amber-900">
                  Resumable Failure ({retryableError.code})
                </span>
                <span className="rounded border border-amber-200 bg-white px-1.5 py-0.5 text-[10px] text-amber-800">
                  attempt {retryableError.attempt}
                </span>
                {activeRunId && (
                  <span className="text-[11px] text-slate-600">run_id: {activeRunId}</span>
                )}
              </div>
              <p className="text-slate-700">
                {autoCountdownEnabled && secondsLeft !== null
                  ? `Auto-retrying in ${secondsLeft}s…`
                  : 'Auto-retry paused. Ready to resume manually.'}
              </p>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <button
              type="button"
              onClick={() => setAutoCountdownEnabled((prev) => !prev)}
              className="inline-flex items-center gap-1 rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 text-xs font-medium text-slate-700 transition hover:bg-slate-50"
            >
              {autoCountdownEnabled ? (
                <>
                  <Pause className="h-3 w-3" />
                  Pause
                </>
              ) : (
                <>
                  <Play className="h-3 w-3" />
                  Resume Timer
                </>
              )}
            </button>

            <button
              type="button"
              disabled={isBusy}
              onClick={onResumeRetry}
              className="inline-flex items-center gap-1 rounded-lg border border-blue-600 bg-blue-600 px-2.5 py-1.5 text-xs font-medium text-white transition hover:bg-blue-700 disabled:opacity-50"
            >
              <RefreshCw className="h-3 w-3" />
              {retryableError.retryLabel}
            </button>

            {selectedFaultMode && (
              <button
                type="button"
                disabled={isBusy}
                onClick={onClearFaultAndResume}
                className="inline-flex items-center gap-1 rounded-lg border border-emerald-200 bg-emerald-50 px-2.5 py-1.5 text-xs font-medium text-emerald-800 transition hover:bg-emerald-100 disabled:opacity-50"
              >
                Clear Fault &amp; Resume
              </button>
            )}
          </div>
        </div>
      )}

      {probeObj && (
        <div className="rounded-lg border border-slate-200 bg-white p-3 text-xs">
          <div className="mb-1.5 flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-1.5 font-semibold text-slate-800">
              {probeObj.prompt_injection_flagged === true ? (
                <ShieldAlert className="h-3.5 w-3.5 text-rose-600" />
              ) : (
                <AlertTriangle className="h-3.5 w-3.5 text-blue-600" />
              )}
              <span>Fault Probe Result (`POST /api/runs/{'{run_id}'}/fault-probe`)</span>
            </div>
            {typeof probeObj.active_fault === 'string' && (
              <span className="font-mono text-[11px] font-medium text-amber-700">
                active_fault: {probeObj.active_fault}
              </span>
            )}
          </div>
          <pre className="overflow-x-auto font-mono text-[11px] text-slate-700">
            {JSON.stringify(probeObj, null, 2)}
          </pre>
        </div>
      )}
    </section>
  );
}

export default FaultRecoveryPanel;
