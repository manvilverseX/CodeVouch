'use client';

import {
  Activity,
  ArrowRight,
  BarChart3,
  CheckCircle2,
  Clock,
  FileCode2,
  FolderGit2,
  Play,
  RefreshCw,
  ShieldCheck,
} from 'lucide-react';
import { EmptyState, InvalidInputState, LoadingState } from '@/components/WorkspaceStates';
import type { WorkspaceView } from '@/components/TopNavHeader';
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

const MODULE_CONTEXT: Record<
  SampleModuleId,
  {
    badge: string;
    summary: string;
    focusAreas: string[];
  }
> = {
  VALENGN: {
    badge: 'Walking Skeleton · Validation',
    summary:
      'Callable banking validation subprogram for account numbers, dates, amounts, and Luhn checksum calculation using centralized ERRCODES.',
    focusAreas: ['Account & date checks', 'Luhn digit validation', 'ERRCODES.cpy mappings'],
  },
  INTCALC: {
    badge: 'Hero Benchmark · Financial Math',
    summary:
      'Batch interest accrual calculator computing daily interest across checking, savings, CD, and loan accounts with ACT/360, ACT/365, and 30/360.',
    focusAreas: ['ROUNDED financial math', 'Day-count conventions', 'ACCTREC.cpy & DATEUTIL.cpy'],
  },
};

function runStatusBadge(status: RunResponse['status']): string {
  switch (status) {
    case 'completed':
      return 'border-emerald-200 bg-emerald-50 text-emerald-700';
    case 'failed':
      return 'border-rose-200 bg-rose-50 text-rose-700';
    case 'running':
      return 'border-blue-200 bg-blue-50 text-blue-700';
    case 'pending':
    default:
      return 'border-amber-200 bg-amber-50 text-amber-700';
  }
}

/**
 * View 1 — Overview landing page introducing CodeVouch, highlighting VALENGN
 * and INTCALC bundled modules, and listing recent verification runs.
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
    <div className="flex flex-col gap-10">
      {/* Hero section answering the core product question */}
      <section className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm sm:p-10">
        <div className="grid grid-cols-1 gap-8 lg:grid-cols-12 lg:items-center">
          <div className="space-y-5 lg:col-span-8">
            <div className="inline-flex items-center gap-2 rounded-full border border-teal-200 bg-teal-50 px-3 py-1 text-xs font-medium text-teal-800">
              <ShieldCheck className="h-3.5 w-3.5 text-teal-600" />
              Does the modernized Java implementation behave like the original COBOL program?
            </div>

            <div className="space-y-3">
              <h1 className="text-3xl font-semibold tracking-tight text-slate-900 sm:text-4xl">
                Modernize with confidence. Verify every change.
              </h1>
              <p className="max-w-2xl text-base leading-relaxed text-slate-600">
                CodeVouch helps developers understand legacy COBOL systems, verify Java behaviour
                against original execution and review the evidence behind every change.
              </p>
            </div>

            <div className="flex flex-wrap items-center gap-3 pt-1">
              <button
                type="button"
                onClick={onStartNewVerification}
                className="inline-flex items-center gap-2 rounded-lg bg-blue-600 px-5 py-2.5 text-sm font-medium text-white shadow-sm transition hover:bg-blue-700"
              >
                <Play className="h-4 w-4" />
                Start New Verification
              </button>

              <button
                type="button"
                onClick={() => onNavigate('analytics')}
                className="inline-flex items-center gap-2 rounded-lg border border-slate-200 bg-white px-5 py-2.5 text-sm font-medium text-slate-700 shadow-sm transition hover:bg-slate-50 hover:text-slate-900"
              >
                <BarChart3 className="h-4 w-4 text-slate-500" />
                Explore Benchmarks
              </button>
            </div>
          </div>

          {/* Minimal 3-step explanation card */}
          <div className="rounded-xl border border-slate-200 bg-slate-50/70 p-5 lg:col-span-4">
            <h2 className="text-xs font-semibold uppercase tracking-wider text-slate-500">
              Three-Stage Evidence Workflow
            </h2>
            <ol className="mt-4 space-y-3.5">
              <li className="flex items-start gap-3">
                <span className="flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-white text-xs font-semibold text-slate-800 ring-1 ring-slate-200">
                  1
                </span>
                <div>
                  <p className="text-sm font-medium text-slate-900">Understand</p>
                  <p className="text-xs text-slate-600">
                    Extract executable rules mapped to 1-based COBOL and copybook lines.
                  </p>
                </div>
              </li>
              <li className="flex items-start gap-3">
                <span className="flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-white text-xs font-semibold text-slate-800 ring-1 ring-slate-200">
                  2
                </span>
                <div>
                  <p className="text-sm font-medium text-slate-900">Verify</p>
                  <p className="text-xs text-slate-600">
                    Compare Java BigDecimal output against COBOL fixtures field-by-field.
                  </p>
                </div>
              </li>
              <li className="flex items-start gap-3">
                <span className="flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-white text-xs font-semibold text-slate-800 ring-1 ring-slate-200">
                  3
                </span>
                <div>
                  <p className="text-sm font-medium text-slate-900">Review</p>
                  <p className="text-xs text-slate-600">
                    Inspect risk flags, accept or edit Java changes, and seal an audit log.
                  </p>
                </div>
              </li>
            </ol>
          </div>
        </div>
      </section>

      {/* Module selection */}
      <section aria-label="Pinned COBOL Sample Modules" className="space-y-4">
        <div className="flex flex-col gap-1 sm:flex-row sm:items-end sm:justify-between">
          <div>
            <h2 className="text-lg font-semibold tracking-tight text-slate-900">
              Choose a COBOL Module to Verify
            </h2>
            <p className="text-sm text-slate-600">
              Both modules include bundled, read-only COBOL source and copybook definitions ready for
              one-click verification.
            </p>
          </div>
        </div>

        <div className="grid grid-cols-1 gap-5 md:grid-cols-2">
          {MODULE_ORDER.map((moduleId) => {
            const sample = BUNDLED_COBOL_SAMPLES[moduleId];
            const info = MODULE_CONTEXT[moduleId];
            const isSelected = selectedModule === moduleId;
            const linesCount = sample.source.split(/\r?\n/).length;

            return (
              <article
                key={moduleId}
                className={`flex flex-col justify-between gap-5 rounded-2xl border bg-white p-6 shadow-sm transition ${
                  isSelected ? 'border-blue-300 ring-1 ring-blue-100' : 'border-slate-200'
                }`}
              >
                <div className="space-y-3">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="inline-flex items-center gap-1.5 rounded-full border border-slate-200 bg-slate-50 px-2.5 py-0.5 text-[11px] font-medium text-slate-700">
                      <FileCode2 className="h-3 w-3 text-blue-600" />
                      {info.badge}
                    </span>
                    <span className="inline-flex items-center gap-1 rounded-full border border-emerald-200 bg-emerald-50 px-2.5 py-0.5 text-[11px] font-medium text-emerald-700">
                      <CheckCircle2 className="h-3 w-3" />
                      Bundled sample ready
                    </span>
                  </div>

                  <div>
                    <div className="flex items-baseline gap-2.5">
                      <h3 className="font-mono text-lg font-semibold text-slate-900">
                        {sample.filename}
                      </h3>
                      <span className="font-mono text-xs text-slate-400">
                        {linesCount} lines
                      </span>
                    </div>
                    <p className="mt-1 text-sm leading-relaxed text-slate-600">{info.summary}</p>
                  </div>

                  <div className="flex flex-wrap items-center gap-1.5 pt-1">
                    {info.focusAreas.map((area) => (
                      <span
                        key={area}
                        className="rounded-md border border-slate-200 bg-slate-50 px-2 py-0.5 text-xs text-slate-600"
                      >
                        {area}
                      </span>
                    ))}
                  </div>
                </div>

                <div className="flex flex-wrap items-center justify-between gap-3 border-t border-slate-100 pt-4">
                  <span className="inline-flex items-center gap-1.5 font-mono text-xs text-slate-500">
                    <FolderGit2 className="h-3.5 w-3.5 text-slate-400" />
                    {sample.copybooks.join(', ')}
                  </span>

                  <div className="flex flex-wrap items-center gap-2">
                    <button
                      type="button"
                      disabled={isExecuting}
                      onClick={() => onOpenModuleWorkspace(moduleId)}
                      className="rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs font-medium text-slate-700 transition hover:bg-slate-50 disabled:opacity-50"
                    >
                      Inspect Source
                    </button>
                    <button
                      type="button"
                      disabled={isExecuting}
                      onClick={() => onStartModuleVerification(moduleId)}
                      className="inline-flex items-center gap-1.5 rounded-lg bg-blue-600 px-3.5 py-2 text-xs font-medium text-white shadow-sm transition hover:bg-blue-700 disabled:cursor-not-allowed disabled:opacity-50"
                    >
                      <Play className="h-3.5 w-3.5" />
                      Start Verification
                    </button>
                  </div>
                </div>
              </article>
            );
          })}
        </div>
      </section>

      {/* Recent activity backed by GET /api/runs */}
      <section aria-label="Recent Verification Activity" className="space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="text-lg font-semibold tracking-tight text-slate-900">Recent Activity</h2>
            <p className="text-sm text-slate-600">
              Live backend verification runs from <code className="font-mono text-xs">GET /api/runs</code>.
            </p>
          </div>

          <button
            type="button"
            disabled={isLoadingRuns}
            onClick={onRefreshRuns}
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs font-medium text-slate-700 shadow-sm transition hover:bg-slate-50 disabled:opacity-50"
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
            description="Choose VALENGN or INTCALC above to create and execute your first verification run, or refresh once the backend has recorded runs."
            action={
              <button
                type="button"
                onClick={onStartNewVerification}
                className="inline-flex items-center gap-1.5 rounded-lg bg-blue-600 px-3.5 py-2 text-xs font-medium text-white shadow-sm transition hover:bg-blue-700"
              >
                Open Verification Workspace
                <ArrowRight className="h-3.5 w-3.5" />
              </button>
            }
          />
        ) : (
          <div className="overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-sm">
            <div className="overflow-x-auto">
              <table className="w-full text-left text-sm">
                <thead className="border-b border-slate-200 bg-slate-50/80 text-xs font-medium uppercase tracking-wider text-slate-500">
                  <tr>
                    <th className="px-4 py-3">Module</th>
                    <th className="px-4 py-3">Run ID</th>
                    <th className="px-4 py-3">Baseline</th>
                    <th className="px-4 py-3">Status</th>
                    <th className="px-4 py-3">Evidence</th>
                    <th className="px-4 py-3 text-right">Action</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 text-slate-700">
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
                      <tr key={item.run_id} className="transition hover:bg-slate-50/70">
                        <td className="px-4 py-3 font-mono text-xs font-semibold text-slate-900">
                          {item.module}
                        </td>
                        <td className="px-4 py-3 font-mono text-xs text-slate-500">
                          {item.run_id}
                        </td>
                        <td className="px-4 py-3">
                          <span className="rounded border border-slate-200 bg-slate-50 px-2 py-0.5 font-mono text-xs text-slate-700">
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
                        <td className="px-4 py-3 text-xs text-slate-600">
                          {rulesCount} rules · {parityCount} parity · {changesCount} changes
                        </td>
                        <td className="px-4 py-3 text-right">
                          <button
                            type="button"
                            onClick={() => onInspectRun(item)}
                            className="inline-flex items-center gap-1 rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 text-xs font-medium text-slate-700 transition hover:bg-slate-50"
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
      </section>
    </div>
  );
}

export default OverviewView;
