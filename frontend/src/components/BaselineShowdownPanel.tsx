'use client';

import { useMemo, useState } from 'react';
import {
  AlertTriangle,
  BarChart3,
  ChevronDown,
  ChevronUp,
  Clock,
  Coins,
  FlaskConical,
  RefreshCw,
  ShieldCheck,
} from 'lucide-react';
import { EmptyState, InvalidInputState } from '@/components/WorkspaceStates';
import { EVAL_SNAPSHOT } from '@/data/eval-snapshot';
import type { RunResponse } from '@/lib/api-types';

type BaselineArm = RunResponse['baseline'];

const ARMS: Array<{ arm: BaselineArm; title: string; subtitle: string; barColor: string }> = [
  {
    arm: 'B0',
    title: 'B0 · One-Shot Baseline',
    subtitle: 'Single prompt + copybooks, zero retries',
    barColor: 'bg-slate-400',
  },
  {
    arm: 'B1',
    title: 'B1 · Compiler Retry Baseline',
    subtitle: 'Same retry budget with javac error feedback only',
    barColor: 'bg-amber-400',
  },
  {
    arm: 'B2',
    title: 'B2 · CodeVouch Evidence Chain',
    subtitle: 'Stage 1 rules, semantic diff & bounded repair',
    barColor: 'bg-emerald-400',
  },
];

interface ArmSummary {
  arm: BaselineArm;
  totalRuns: number;
  completedRuns: number;
  failedRuns: number;
  parityMatched: number;
  parityTotal: number;
  parityPercent: number | null;
  totalTokens: number;
  totalCostScaled: number;
  totalCostUsd: string;
  medianWallMs: number | null;
  totalRepairs: number;
}

function computeMedian(values: number[]): number | null {
  if (values.length === 0) {
    return null;
  }
  const sorted = [...values].sort((a, b) => a - b);
  const mid = Math.floor(sorted.length / 2);
  if (sorted.length % 2 === 1) {
    return sorted[mid];
  }
  return Math.round((sorted[mid - 1] + sorted[mid]) / 2);
}

function formatScaledUsd(scaled: number): string {
  return (scaled / 1_000_000).toFixed(6).replace(/0+$/, '').replace(/\.$/, '.00');
}

function summarizeArms(runs: RunResponse[]): Record<BaselineArm, ArmSummary> {
  const buckets: Record<
    BaselineArm,
    ArmSummary & { wallTimes: number[] }
  > = {
    B0: {
      arm: 'B0',
      totalRuns: 0,
      completedRuns: 0,
      failedRuns: 0,
      parityMatched: 0,
      parityTotal: 0,
      parityPercent: null,
      totalTokens: 0,
      totalCostScaled: 0,
      totalCostUsd: '0.00',
      medianWallMs: null,
      totalRepairs: 0,
      wallTimes: [],
    },
    B1: {
      arm: 'B1',
      totalRuns: 0,
      completedRuns: 0,
      failedRuns: 0,
      parityMatched: 0,
      parityTotal: 0,
      parityPercent: null,
      totalTokens: 0,
      totalCostScaled: 0,
      totalCostUsd: '0.00',
      medianWallMs: null,
      totalRepairs: 0,
      wallTimes: [],
    },
    B2: {
      arm: 'B2',
      totalRuns: 0,
      completedRuns: 0,
      failedRuns: 0,
      parityMatched: 0,
      parityTotal: 0,
      parityPercent: null,
      totalTokens: 0,
      totalCostScaled: 0,
      totalCostUsd: '0.00',
      medianWallMs: null,
      totalRepairs: 0,
      wallTimes: [],
    },
  };

  for (const run of runs) {
    const bucket = buckets[run.baseline];
    bucket.totalRuns += 1;
    if (run.status === 'completed') {
      bucket.completedRuns += 1;
    } else if (run.status === 'failed') {
      bucket.failedRuns += 1;
    }
    bucket.totalRepairs += run.repair_attempts ?? 0;

    const parityList =
      run.parity_results && run.parity_results.length > 0
        ? run.parity_results
        : (run.changes ?? []).flatMap((c) => c.parity_results ?? []);
    for (const p of parityList) {
      if (p.verdict === 'skipped') {
        continue;
      }
      bucket.parityTotal += 1;
      if (p.verdict === 'match') {
        bucket.parityMatched += 1;
      }
    }

    let runWallMs = 0;
    let hasWallMs = false;
    for (const entry of run.token_ledger ?? []) {
      bucket.totalTokens += entry.total_tokens;
      const parsedCost = Number.parseFloat(entry.estimated_cost_usd);
      if (Number.isFinite(parsedCost)) {
        bucket.totalCostScaled += Math.round(parsedCost * 1_000_000);
      }
      runWallMs += entry.latency_ms;
      hasWallMs = true;
    }
    if (hasWallMs) {
      bucket.wallTimes.push(runWallMs);
    }
  }

  for (const arm of ['B0', 'B1', 'B2'] as const) {
    const b = buckets[arm];
    b.parityPercent =
      b.parityTotal > 0 ? Math.round((b.parityMatched / b.parityTotal) * 100) : null;
    b.totalCostUsd = formatScaledUsd(b.totalCostScaled);
    b.medianWallMs = computeMedian(b.wallTimes);
  }

  return buckets;
}

interface FailureLogRow {
  runId: string;
  arm: BaselineArm;
  module: string;
  kind: string;
  detail: string;
}

function collectFailureLog(runs: RunResponse[]): FailureLogRow[] {
  const rows: FailureLogRow[] = [];
  for (const run of runs) {
    if (run.status === 'failed') {
      rows.push({
        runId: run.run_id,
        arm: run.baseline,
        module: run.module,
        kind: 'run_failed',
        detail: `Run exited with status "failed" (repair_attempts=${run.repair_attempts ?? 0}).`,
      });
    }
    const parityList =
      run.parity_results && run.parity_results.length > 0
        ? run.parity_results
        : (run.changes ?? []).flatMap((c) => c.parity_results ?? []);
    for (const p of parityList) {
      if (p.verdict === 'mismatch' || p.verdict === 'legacy_error' || p.verdict === 'candidate_error') {
        const diffCount = p.diffs?.length ?? 0;
        rows.push({
          runId: run.run_id,
          arm: run.baseline,
          module: run.module,
          kind: p.verdict,
          detail: `${p.case_id} (${p.channel}): ${diffCount} diff(s)`,
        });
      }
    }
  }
  return rows;
}

export interface BaselineShowdownPanelProps {
  runs: RunResponse[];
  isLoadingRuns: boolean;
  runsError: {
    status?: number;
    code: string;
    message: string;
    retryable: boolean;
    attempt: number;
    rawDetail?: unknown;
  } | null;
  onRefreshRuns: () => void;
  onDismissError: () => void;
}

/**
 * Phase 4 Baseline Showdown Dashboard comparing B0, B1, and B2 strictly from
 * live `GET /api/runs` data plus the verified `eval/RESULTS.md` & `mutation-intcalc-001`
 * snapshot, never fabricating benchmark scores.
 */
export function BaselineShowdownPanel({
  runs,
  isLoadingRuns,
  runsError,
  onRefreshRuns,
  onDismissError,
}: BaselineShowdownPanelProps) {
  const [showMutants, setShowMutants] = useState(false);

  const armSummaries = useMemo(() => summarizeArms(runs), [runs]);
  const failureRows = useMemo(() => collectFailureLog(runs), [runs]);

  const maxTokens = Math.max(
    1,
    armSummaries.B0.totalTokens,
    armSummaries.B1.totalTokens,
    armSummaries.B2.totalTokens,
  );
  const maxWallMs = Math.max(
    1,
    armSummaries.B0.medianWallMs ?? 0,
    armSummaries.B1.medianWallMs ?? 0,
    armSummaries.B2.medianWallMs ?? 0,
  );
  const maxCostScaled = Math.max(
    1,
    armSummaries.B0.totalCostScaled,
    armSummaries.B1.totalCostScaled,
    armSummaries.B2.totalCostScaled,
  );

  const { mutationRun } = EVAL_SNAPSHOT;
  const hasLiveRuns = runs.length > 0;

  return (
    <div className="flex flex-col gap-6">
      <section className="flex flex-col gap-3 rounded-xl border border-slate-800 bg-slate-900/60 p-4 sm:flex-row sm:items-center sm:justify-between">
        <div className="space-y-1">
          <div className="flex flex-wrap items-center gap-2">
            <BarChart3 className="h-4 w-4 text-emerald-400" />
            <h2 className="text-sm font-semibold text-slate-100">
              Baseline Showdown Dashboard (B0 vs. B1 vs. B2)
            </h2>
            <span className="rounded-full border border-amber-500/40 bg-amber-500/10 px-2.5 py-0.5 font-mono text-[11px] text-amber-200">
              eval/RESULTS.md: {EVAL_SNAPSHOT.scoredRunsRecorded}/{EVAL_SNAPSHOT.scoredRunsTarget} scored runs
            </span>
          </div>
          <p className="text-xs text-slate-400">
            Live arm metrics come directly from <code className="font-mono">GET /api/runs</code>;
            protocol target is {EVAL_SNAPSHOT.protocolNote}
          </p>
        </div>

        <button
          type="button"
          disabled={isLoadingRuns}
          onClick={onRefreshRuns}
          className="inline-flex w-fit items-center gap-1.5 rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-xs font-medium text-slate-200 transition hover:border-slate-600 hover:text-white disabled:opacity-50"
        >
          <RefreshCw className={`h-3.5 w-3.5 ${isLoadingRuns ? 'animate-spin' : ''}`} />
          {isLoadingRuns ? 'Refreshing…' : 'Refresh Live Runs'}
        </button>
      </section>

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
          onReset={onDismissError}
          resetLabel="Dismiss"
        />
      )}

      <div
        role="note"
        className="flex items-start gap-3 rounded-xl border border-sky-500/35 bg-sky-500/10 p-4 text-xs text-sky-200"
      >
        <Clock className="mt-0.5 h-4 w-4 shrink-0 text-sky-300" />
        <div className="space-y-1">
          <p className="font-semibold">
            {hasLiveRuns
              ? `Showing ${runs.length} live session run(s) from GET /api/runs (eval/RESULTS.md records ${EVAL_SNAPSHOT.scoredRunsRecorded}/${EVAL_SNAPSHOT.scoredRunsTarget} scored runs)`
              : `Pending Phase 4B live N=5 runs (${EVAL_SNAPSHOT.scoredRunsRecorded} of ${EVAL_SNAPSHOT.scoredRunsTarget} scored runs recorded)`}
          </p>
          <p className="text-sky-200/85">
            No synthetic B0/B1/B2 scores are generated here. Execute B0, B1, or B2 runs in the
            3-Stage Evidence Chain tab or run the live Phase 4B benchmark suite to populate charts.
          </p>
        </div>
      </div>

      <section aria-label="Baseline Arm Summary Cards" className="grid grid-cols-1 gap-4 md:grid-cols-3">
        {ARMS.map(({ arm, title, subtitle }) => {
          const s = armSummaries[arm];
          return (
            <article
              key={arm}
              className="flex flex-col gap-3 rounded-xl border border-slate-800 bg-slate-900/60 p-4"
            >
              <div className="flex items-start justify-between gap-2 border-b border-slate-800 pb-3">
                <div>
                  <h3 className="text-sm font-semibold text-slate-100">{title}</h3>
                  <p className="text-xs text-slate-400">{subtitle}</p>
                </div>
                <span
                  className={`rounded-full border px-2 py-0.5 font-mono text-[11px] ${
                    s.totalRuns > 0
                      ? 'border-emerald-500/40 bg-emerald-500/10 text-emerald-300'
                      : 'border-amber-500/40 bg-amber-500/10 text-amber-200'
                  }`}
                >
                  {s.totalRuns > 0 ? `${s.totalRuns} run${s.totalRuns === 1 ? '' : 's'}` : 'Pending'}
                </span>
              </div>

              <dl className="grid grid-cols-2 gap-2.5 text-xs">
                <div className="rounded-lg border border-slate-800 bg-slate-950 p-2.5">
                  <dt className="text-[10px] font-mono uppercase text-slate-400">Observed Parity</dt>
                  <dd className="mt-0.5 font-mono text-sm font-semibold text-slate-100">
                    {s.parityPercent !== null
                      ? `${s.parityPercent}% (${s.parityMatched}/${s.parityTotal})`
                      : 'Pending'}
                  </dd>
                </div>
                <div className="rounded-lg border border-slate-800 bg-slate-950 p-2.5">
                  <dt className="text-[10px] font-mono uppercase text-slate-400">Median Wall Time</dt>
                  <dd className="mt-0.5 font-mono text-sm font-semibold text-slate-100">
                    {s.medianWallMs !== null ? `${s.medianWallMs} ms` : 'Pending'}
                  </dd>
                </div>
                <div className="rounded-lg border border-slate-800 bg-slate-950 p-2.5">
                  <dt className="text-[10px] font-mono uppercase text-slate-400">Total Tokens</dt>
                  <dd className="mt-0.5 font-mono text-sm font-semibold text-slate-100">
                    {s.totalRuns > 0 ? s.totalTokens.toLocaleString() : '0'}
                  </dd>
                </div>
                <div className="rounded-lg border border-slate-800 bg-slate-950 p-2.5">
                  <dt className="text-[10px] font-mono uppercase text-slate-400">Est. Cost (USD)</dt>
                  <dd className="mt-0.5 font-mono text-sm font-semibold text-slate-100">
                    ${s.totalCostUsd}
                  </dd>
                </div>
              </dl>

              <div className="flex items-center justify-between text-[11px] font-mono text-slate-400">
                <span>Completed: {s.completedRuns}</span>
                <span>Failed: {s.failedRuns}</span>
                <span>Repairs: {s.totalRepairs}</span>
              </div>
            </article>
          );
        })}
      </section>

      <section
        aria-label="Baseline Comparison Charts"
        className="flex flex-col gap-4 rounded-xl border border-slate-800 bg-slate-900/60 p-4"
      >
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h3 className="text-sm font-semibold text-slate-100">
            Observed Arm Comparison Charts
          </h3>
          <span className="font-mono text-[11px] text-slate-400">
            Source: live GET /api/runs ({runs.length} run{runs.length === 1 ? '' : 's'})
          </span>
        </div>

        {!hasLiveRuns ? (
          <EmptyState
            title="Pending Phase 4B live N=5 runs"
            description="No live B0, B1, or B2 runs have been returned by GET /api/runs yet. Charts will populate automatically once runs are executed."
          />
        ) : (
          <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
            <div className="space-y-3 rounded-lg border border-slate-800 bg-slate-950 p-4">
              <div className="text-xs font-semibold text-slate-200">Observed Parity (%)</div>
              {ARMS.map(({ arm, barColor }) => {
                const pct = armSummaries[arm].parityPercent;
                return (
                  <div key={`parity-${arm}`} className="space-y-1">
                    <div className="flex justify-between font-mono text-xs text-slate-300">
                      <span>{arm}</span>
                      <span>{pct !== null ? `${pct}%` : 'N/A'}</span>
                    </div>
                    <div className="h-2.5 w-full overflow-hidden rounded-full bg-slate-800">
                      <div
                        className={`h-full rounded-full transition-all ${barColor}`}
                        style={{ width: `${pct ?? 0}%` }}
                      />
                    </div>
                  </div>
                );
              })}
            </div>

            <div className="space-y-3 rounded-lg border border-slate-800 bg-slate-950 p-4">
              <div className="flex items-center gap-1.5 text-xs font-semibold text-slate-200">
                <Coins className="h-3.5 w-3.5 text-amber-400" />
                <span>Tokens &amp; List-Price Cost (USD)</span>
              </div>
              {ARMS.map(({ arm, barColor }) => {
                const s = armSummaries[arm];
                const widthPct =
                  s.totalTokens > 0
                    ? Math.max(4, Math.round((s.totalTokens / maxTokens) * 100))
                    : s.totalCostScaled > 0
                      ? Math.max(4, Math.round((s.totalCostScaled / maxCostScaled) * 100))
                      : 0;
                return (
                  <div key={`tokens-${arm}`} className="space-y-1">
                    <div className="flex justify-between font-mono text-xs text-slate-300">
                      <span>{arm}</span>
                      <span>
                        {s.totalTokens.toLocaleString()} tok · ${s.totalCostUsd}
                      </span>
                    </div>
                    <div className="h-2.5 w-full overflow-hidden rounded-full bg-slate-800">
                      <div
                        className={`h-full rounded-full transition-all ${barColor}`}
                        style={{ width: `${widthPct}%` }}
                      />
                    </div>
                  </div>
                );
              })}
            </div>

            <div className="space-y-3 rounded-lg border border-slate-800 bg-slate-950 p-4">
              <div className="flex items-center gap-1.5 text-xs font-semibold text-slate-200">
                <Clock className="h-3.5 w-3.5 text-sky-400" />
                <span>Median Wall Time (ms)</span>
              </div>
              {ARMS.map(({ arm, barColor }) => {
                const wall = armSummaries[arm].medianWallMs;
                const widthPct =
                  wall !== null && wall > 0 ? Math.max(4, Math.round((wall / maxWallMs) * 100)) : 0;
                return (
                  <div key={`wall-${arm}`} className="space-y-1">
                    <div className="flex justify-between font-mono text-xs text-slate-300">
                      <span>{arm}</span>
                      <span>{wall !== null ? `${wall} ms` : 'N/A'}</span>
                    </div>
                    <div className="h-2.5 w-full overflow-hidden rounded-full bg-slate-800">
                      <div
                        className={`h-full rounded-full transition-all ${barColor}`}
                        style={{ width: `${widthPct}%` }}
                      />
                    </div>
                  </div>
                );
              })}
            </div>
          </div>
        )}
      </section>

      <section
        aria-label="Verified Mutation Testing Results"
        className="flex flex-col gap-4 rounded-xl border border-slate-800 bg-slate-900/60 p-4"
      >
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <FlaskConical className="h-4 w-4 text-purple-400" />
            <div>
              <h3 className="text-sm font-semibold text-slate-100">
                Mutation Testing Results ({mutationRun.runId})
              </h3>
              <p className="text-xs text-slate-400">
                Verified from <code className="font-mono">eval/RESULTS.md</code> and{' '}
                <code className="font-mono">reports/runs/mutation-intcalc-001.jsonl</code>
              </p>
            </div>
          </div>

          <span className="inline-flex items-center gap-1 rounded-full border border-emerald-500/40 bg-emerald-500/10 px-3 py-1 font-mono text-xs font-semibold text-emerald-300">
            <ShieldCheck className="h-3.5 w-3.5" />
            COBOL Kill Rate: {mutationRun.cobolKilled}/{mutationRun.cobolTested} (
            {mutationRun.cobolKillRate})
          </span>
        </div>

        <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
          <div className="rounded-lg border border-slate-800 bg-slate-950 p-3">
            <div className="text-[10px] font-mono uppercase text-slate-400">Module</div>
            <div className="mt-0.5 font-mono text-sm font-semibold text-slate-100">
              {mutationRun.module}
            </div>
          </div>
          <div className="rounded-lg border border-slate-800 bg-slate-950 p-3">
            <div className="text-[10px] font-mono uppercase text-slate-400">
              COBOL Killed / Tested
            </div>
            <div className="mt-0.5 font-mono text-sm font-semibold text-emerald-300">
              {mutationRun.cobolKilled} / {mutationRun.cobolTested} (invalid:{' '}
              {mutationRun.cobolInvalid})
            </div>
          </div>
          <div className="rounded-lg border border-slate-800 bg-slate-950 p-3">
            <div className="text-[10px] font-mono uppercase text-slate-400">Fixture Cases</div>
            <div className="mt-0.5 font-mono text-sm font-semibold text-slate-100">
              {mutationRun.cases} cases
            </div>
          </div>
          <div className="rounded-lg border border-slate-800 bg-slate-950 p-3">
            <div className="text-[10px] font-mono uppercase text-slate-400">Java PIT Kill Rate</div>
            <div className="mt-0.5 font-mono text-xs font-semibold text-amber-300">
              {mutationRun.javaKillRateLabel}
            </div>
          </div>
        </div>

        <div>
          <button
            type="button"
            onClick={() => setShowMutants((prev) => !prev)}
            className="inline-flex items-center gap-1.5 rounded-md border border-slate-700 bg-slate-950 px-3 py-1.5 text-xs font-medium text-slate-200 transition hover:bg-slate-800"
          >
            {showMutants ? <ChevronUp className="h-3.5 w-3.5" /> : <ChevronDown className="h-3.5 w-3.5" />}
            {showMutants ? 'Hide' : 'Show'} {mutationRun.mutants.length} COBOL Mutants (M-001..M-018)
          </button>

          {showMutants && (
            <div className="mt-3 grid grid-cols-2 gap-2 sm:grid-cols-3 md:grid-cols-6">
              {mutationRun.mutants.map((item) => (
                <div
                  key={item.mutant}
                  className="rounded-lg border border-emerald-500/30 bg-emerald-500/5 px-2.5 py-2 font-mono text-[11px]"
                >
                  <div className="flex items-center justify-between text-emerald-300">
                    <span className="font-semibold">{item.mutant}</span>
                    <span>{item.outcome}</span>
                  </div>
                  <div className="mt-0.5 truncate text-[10px] text-slate-400">{item.killedBy}</div>
                </div>
              ))}
            </div>
          )}
        </div>
      </section>

      <section
        aria-label="Honest Failure Log"
        className="flex flex-col gap-3 rounded-xl border border-slate-800 bg-slate-900/60 p-4"
      >
        <div className="flex items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <AlertTriangle className="h-4 w-4 text-rose-400" />
            <h3 className="text-sm font-semibold text-slate-100">Honest Failure Log</h3>
          </div>
          <span className="font-mono text-xs text-slate-400">
            {failureRows.length} event{failureRows.length === 1 ? '' : 's'}
          </span>
        </div>

        {failureRows.length === 0 ? (
          <p className="rounded-lg border border-slate-800 bg-slate-950 px-3.5 py-2.5 text-xs text-slate-400">
            No live failures recorded yet (`eval/RESULTS.md` records 0 of 30 scored runs).
          </p>
        ) : (
          <div className="overflow-x-auto rounded-lg border border-slate-800 bg-slate-950">
            <table className="w-full text-left font-mono text-xs">
              <thead className="border-b border-slate-800 text-[11px] uppercase text-slate-400">
                <tr>
                  <th className="px-3 py-2">Arm</th>
                  <th className="px-3 py-2">Module</th>
                  <th className="px-3 py-2">Run ID</th>
                  <th className="px-3 py-2">Failure Kind</th>
                  <th className="px-3 py-2">Detail</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/70 text-slate-200">
                {failureRows.map((row, idx) => (
                  <tr key={`${row.runId}-${row.kind}-${idx}`}>
                    <td className="px-3 py-2 font-semibold">{row.arm}</td>
                    <td className="px-3 py-2">{row.module}</td>
                    <td className="px-3 py-2 text-slate-400">{row.runId}</td>
                    <td className="px-3 py-2 text-rose-300">{row.kind}</td>
                    <td className="px-3 py-2 text-slate-300">{row.detail}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </div>
  );
}

export default BaselineShowdownPanel;
