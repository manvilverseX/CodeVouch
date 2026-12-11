'use client';

import {
  Activity,
  ArrowRight,
  Clock,
  RefreshCw,
} from 'lucide-react';
import ApiEndpointBadge from '@/components/ApiEndpointBadge';
import type { WorkspaceView } from '@/components/TopNavHeader';
import { EmptyState, InvalidInputState, LoadingState } from '@/components/WorkspaceStates';
import { BUNDLED_COBOL_SAMPLES, type SampleModuleId } from '@/data/mock-samples';
import type { RunResponse } from '@/lib/api-types';

export interface OverviewViewProps {
  selectedModule: SampleModuleId;
  runs: RunResponse[];
  isLoadingRuns: boolean;
  isExecuting: boolean;
  runsError: {
    status?: number;
    code: string;
    message: string;
    retryable: boolean;
    attempt: number;
    rawDetail?: unknown;
  } | null;
  onStartNewVerification: () => void;
  onStartModuleVerification: (moduleId: SampleModuleId) => void;
  onOpenModuleWorkspace: (moduleId: SampleModuleId) => void;
  onInspectRun: (run: RunResponse) => void;
  onRefreshRuns: () => void;
  onDismissRunsError: () => void;
  onNavigate: (view: WorkspaceView) => void;
}

const MODULE_ORDER: SampleModuleId[] = ['VALENGN', 'INTCALC'];

const MODULE_DETAILS: Record<
  SampleModuleId,
  {
    badge: string;
    bullets: string[];
  }
> = {
  VALENGN: {
    badge: 'Walking Skeleton',
    bullets: [
      'Pure callable LINKAGE subprogram',
      'Copybook ERRCODES.cpy & Luhn validation',
    ],
  },
  INTCALC: {
    badge: 'Hero Benchmark · Financial Math',
    bullets: [
      'COMP-3 packed decimals & ACT/360 · 365 math',
      'Catch comment-vs-code rounding discrepancy',
    ],
  },
};

function runStatusBadge(status: RunResponse['status']): string {
  switch (status) {
    case 'completed':
      return 'border-emerald-400/35 bg-[#0D3B32] text-emerald-200';
    case 'failed':
      return 'border-rose-300/35 bg-[#5E111B] text-rose-200';
    case 'running':
      return 'border-sky-300/35 bg-sky-950/60 text-sky-200';
    case 'pending':
    default:
      return 'border-amber-300/35 bg-amber-950/60 text-amber-200';
  }
}

/**
 * View 1 — Overview styled directly after the burgundy & champagne reference
 * architecture: framed geometric hero, VALENGN & INTCALC action cards, contract
 * footer strip, and live Recent Activity backed by `GET /api/runs`.
 */
export function OverviewView({
  selectedModule,
  runs,
  isLoadingRuns,
  isExecuting,
  runsError,
  onStartNewVerification,
  onStartModuleVerification,
  onOpenModuleWorkspace,
  onInspectRun,
  onRefreshRuns,
  onDismissRunsError,
  onNavigate,
}: OverviewViewProps) {
  return (
    <div className="flex flex-col">
      {/* Framed Hero Band matching visual reference */}
      <section className="relative overflow-hidden border-b border-[#F5E1C8]/15 bg-[#6E1821] cv-hero-grid">
        {/* Subtle decorative corner architectural lines */}
        <svg
          aria-hidden="true"
          className="pointer-events-none absolute inset-0 h-full w-full opacity-25"
          preserveAspectRatio="none"
          viewBox="0 0 1200 440"
        >
          <line x1="0" y1="80" x2="260" y2="260" stroke="#F5E1C8" strokeOpacity="0.28" strokeWidth="1" />
          <line x1="220" y1="0" x2="0" y2="220" stroke="#F5E1C8" strokeOpacity="0.22" strokeWidth="1" />
          <line x1="1200" y1="70" x2="940" y2="260" stroke="#F5E1C8" strokeOpacity="0.28" strokeWidth="1" />
          <line x1="980" y1="0" x2="1200" y2="220" stroke="#F5E1C8" strokeOpacity="0.22" strokeWidth="1" />
          <rect
            x="40"
            y="24"
            width="1120"
            height="392"
            fill="none"
            stroke="#F5E1C8"
            strokeOpacity="0.16"
            strokeWidth="1"
          />
        </svg>

        <div className="relative mx-auto flex max-w-4xl flex-col items-center px-4 py-16 text-center sm:px-6 sm:py-20">
          <span className="inline-flex items-center rounded-full bg-[#F5E1C8] px-3.5 py-1 text-[10px] font-semibold uppercase tracking-[0.14em] text-[#4A0D15] shadow-sm">
            Verified AI Modernization · Track 1 PS-01
          </span>

          <h1 className="mt-6 font-serif text-4xl font-semibold leading-[1.1] tracking-tight text-[#FFF9F2] sm:text-5xl lg:text-[54px]">
            Modernize with confidence.
            <br />
            Verify every change.
          </h1>

          <p className="mt-5 max-w-2xl text-sm leading-relaxed text-[#E9C9C2] sm:text-base">
            CodeVouch extracts business rules, tests Java behaviour against legacy execution, and
            prepares verifiable evidence with cryptographic audit traceability.
          </p>

          <div className="mt-8 flex flex-wrap items-center justify-center gap-3.5">
            <button
              type="button"
              onClick={onStartNewVerification}
              className="inline-flex items-center gap-2 rounded-lg bg-[#F5E1C8] px-5 py-2.5 text-sm font-semibold text-[#4A0D15] shadow-sm transition hover:bg-[#FBF0DF]"
            >
              <span>Start New Verification</span>
              <ArrowRight className="h-4 w-4" />
            </button>

            <button
              type="button"
              onClick={() => onNavigate('analytics')}
              className="inline-flex items-center gap-2 rounded-lg border border-[#F5E1C8]/35 bg-[#58131A]/75 px-5 py-2.5 text-sm font-medium text-[#FFF9F2] transition hover:bg-[#58131A]"
            >
              View Benchmark Results
            </button>
          </div>
        </div>
      </section>

      {/* Module Selection Band */}
      <section aria-label="Pinned COBOL Sample Modules" className="bg-[#4B0E16] px-4 py-12 sm:px-6">
        <div className="mx-auto max-w-4xl">
          <div className="text-center">
            <h2 className="text-xl font-semibold tracking-tight text-[#FFF9F2] sm:text-2xl">
              Choose a COBOL Module to Verify
            </h2>
            <p className="mt-1.5 text-sm text-[#CFA69F]">
              Select a bundled module to analyze, test, and translate.
            </p>
          </div>

          <div className="mt-7 grid grid-cols-1 gap-5 md:grid-cols-2">
            {MODULE_ORDER.map((moduleId) => {
              const sample = BUNDLED_COBOL_SAMPLES[moduleId];
              const meta = MODULE_DETAILS[moduleId];
              const isSelected = selectedModule === moduleId;
              const linesCount = sample.source.split(/\r?\n/).length;

              return (
                <article
                  key={moduleId}
                  className={`flex flex-col justify-between gap-5 rounded-xl border bg-[#5A131C]/80 p-6 transition ${
                    isSelected
                      ? 'border-[#F5E1C8]/45 shadow-lg shadow-black/20'
                      : 'border-[#F5E1C8]/20 hover:border-[#F5E1C8]/35'
                  }`}
                >
                  <div className="space-y-4">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <h3 className="font-mono text-base font-semibold text-[#FFF9F2]">
                        {sample.filename}
                      </h3>

                      <div className="flex flex-wrap items-center gap-1.5">
                        <span className="rounded-full border border-[#F5E1C8]/20 bg-[#4B0E16] px-2.5 py-0.5 font-mono text-[11px] text-[#E6C6BF]">
                          {linesCount} lines
                        </span>
                        <span className="rounded-full border border-[#F5E1C8]/20 bg-[#4B0E16] px-2.5 py-0.5 text-[11px] text-[#E6C6BF]">
                          {meta.badge}
                        </span>
                      </div>
                    </div>

                    <ul className="space-y-1.5 text-xs leading-relaxed text-[#E6C6BF]">
                      {meta.bullets.map((bullet) => (
                        <li key={bullet} className="flex items-start gap-2">
                          <span className="text-[#F5E1C8]">•</span>
                          <span>{bullet}</span>
                        </li>
                      ))}
                    </ul>
                  </div>

                  <div className="space-y-2.5">
                    <button
                      type="button"
                      disabled={isExecuting}
                      onClick={() => onStartModuleVerification(moduleId)}
                      className="w-full rounded-lg bg-[#F5E1C8] px-4 py-2.5 text-center text-xs font-semibold text-[#4A0D15] shadow-sm transition hover:bg-[#FBF0DF] disabled:cursor-not-allowed disabled:opacity-50"
                    >
                      Verify {moduleId}
                    </button>
                    <div className="flex items-center justify-between font-mono text-[11px] text-[#C89D95]">
                      <span>Copybooks: {sample.copybooks.join(', ')}</span>
                      <button
                        type="button"
                        disabled={isExecuting}
                        onClick={() => onOpenModuleWorkspace(moduleId)}
                        className="underline decoration-[#F5E1C8]/40 underline-offset-2 transition hover:text-[#FFF9F2]"
                      >
                        Inspect source
                      </button>
                    </div>
                  </div>
                </article>
              );
            })}
          </div>
        </div>
      </section>

      {/* Hairline System Telemetry Strip */}
      <div className="border-y border-[#F5E1C8]/15 bg-[#440B12] px-4 py-3 sm:px-6">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-2 text-[11px] text-[#C89D95]">
          <p>
            GnuCOBOL Sandbox: Ready · Java Runtime: Ready · Audit Trail: SHA-256 (C1–C16 Contracts)
          </p>
          <ApiEndpointBadge />
        </div>
      </div>

      {/* Live Recent Activity Section */}
      <section aria-label="Recent Verification Activity" className="bg-[#4B0E16] px-4 py-10 sm:px-6">
        <div className="mx-auto max-w-6xl space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <h2 className="text-base font-semibold text-[#FFF9F2]">Recent Activity</h2>
              <p className="text-xs text-[#CFA69F]">
                Live backend verification runs from <code className="font-mono">GET /api/runs</code>.
              </p>
            </div>

            <button
              type="button"
              disabled={isLoadingRuns}
              onClick={onRefreshRuns}
              className="inline-flex items-center gap-1.5 rounded-lg border border-[#F5E1C8]/25 bg-[#5A131C] px-3 py-1.5 text-xs font-medium text-[#FFF9F2] transition hover:bg-[#6A1923] disabled:opacity-50"
            >
              <RefreshCw className={`h-3.5 w-3.5 ${isLoadingRuns ? 'animate-spin' : ''}`} />
              {isLoadingRuns ? 'Refreshing…' : 'Refresh Runs'}
            </button>
          </div>

          {runsError && (
            <InvalidInputState
              status={runsError.status}
              code={runsError.code}
              message={runsError.message}
              retryable={runsError.retryable}
              attempt={runsError.attempt}
              rawDetail={runsError.rawDetail}
              onRetry={onRefreshRuns}
              retryLabel="Retry GET /api/runs"
              onReset={onDismissRunsError}
              resetLabel="Dismiss"
            />
          )}

          {isLoadingRuns && runs.length === 0 ? (
            <LoadingState
              title="Loading recent runs…"
              description="Fetching verification runs recorded by the backend API."
            />
          ) : runs.length === 0 ? (
            <EmptyState
              title="No verification runs recorded in this session yet"
              description="Select Verify VALENGN or Verify INTCALC above to create and run your first live verification."
              action={
                <button
                  type="button"
                  onClick={onStartNewVerification}
                  className="inline-flex items-center gap-1.5 rounded-lg bg-[#F5E1C8] px-3.5 py-2 text-xs font-semibold text-[#4A0D15] transition hover:bg-[#FBF0DF]"
                >
                  Open Verification Workspace
                  <ArrowRight className="h-3.5 w-3.5" />
                </button>
              }
            />
          ) : (
            <div className="overflow-hidden rounded-xl border border-[#F5E1C8]/20 bg-[#5A131C]/80">
              <div className="overflow-x-auto">
                <table className="w-full text-left text-sm">
                  <thead className="border-b border-[#F5E1C8]/15 bg-[#420B12] text-[11px] font-medium uppercase tracking-wider text-[#C89D95]">
                    <tr>
                      <th className="px-4 py-3">Module</th>
                      <th className="px-4 py-3">Run ID</th>
                      <th className="px-4 py-3">Baseline</th>
                      <th className="px-4 py-3">Status</th>
                      <th className="px-4 py-3">Evidence</th>
                      <th className="px-4 py-3 text-right">Action</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-[#F5E1C8]/10 text-[#E6C6BF]">
                    {runs.slice(0, 8).map((item) => {
                      const rulesCount = item.rules?.length ?? 0;
                      const changesCount = item.changes?.length ?? 0;
                      const parityCount =
                        item.parity_results?.length ??
                        (item.changes ?? []).reduce(
                          (sum, c) => sum + (c.parity_results?.length ?? 0),
                          0,
                        );

                      return (
                        <tr key={item.run_id} className="transition hover:bg-[#6A1822]/50">
                          <td className="px-4 py-3 font-mono text-xs font-semibold text-[#FFF9F2]">
                            {item.module}
                          </td>
                          <td className="px-4 py-3 font-mono text-xs text-[#C89D95]">
                            {item.run_id}
                          </td>
                          <td className="px-4 py-3">
                            <span className="rounded border border-[#F5E1C8]/20 bg-[#4B0E16] px-2 py-0.5 font-mono text-xs text-[#F5E1C8]">
                              {item.baseline}
                            </span>
                          </td>
                          <td className="px-4 py-3">
                            <span
                              className={`inline-flex items-center gap-1 rounded-full border px-2.5 py-0.5 text-xs font-medium ${runStatusBadge(
                                item.status,
                              )}`}
                            >
                              {item.status === 'running' ? (
                                <Activity className="h-3 w-3" />
                              ) : (
                                <Clock className="h-3 w-3" />
                              )}
                              {item.status}
                            </span>
                          </td>
                          <td className="px-4 py-3 text-xs text-[#DFBDBA]">
                            {rulesCount} rules · {parityCount} parity · {changesCount} changes
                          </td>
                          <td className="px-4 py-3 text-right">
                            <button
                              type="button"
                              onClick={() => onInspectRun(item)}
                              className="inline-flex items-center gap-1 rounded-lg border border-[#F5E1C8]/25 bg-[#4B0E16] px-2.5 py-1.5 text-xs font-medium text-[#F5E1C8] transition hover:bg-[#6E1821]"
                            >
                              View Results
                              <ArrowRight className="h-3 w-3" />
                            </button>
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            </div>
          )}
        </div>
      </section>
    </div>
  );
}

export default OverviewView;
