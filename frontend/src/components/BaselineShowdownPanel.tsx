'use client';

import { useMemo, useState } from 'react';
import {
  AlertTriangle,
  ArrowLeft,
  BarChart3,
  ChevronDown,
  ChevronUp,
  Clock,
  Coins,
  Database,
  FlaskConical,
  Play,
  RefreshCw,
  ShieldCheck,
} from 'lucide-react';
import ScrollReveal from '@/components/ScrollReveal';
import { EmptyState, InvalidInputState } from '@/components/WorkspaceStates';
import { EVAL_SNAPSHOT } from '@/data/eval-snapshot';
import type { RunResponse } from '@/lib/api-types';

type BaselineArm = RunResponse['baseline'];

const ARMS: Array<{ arm: BaselineArm; title: string; subtitle: string; barColor: string }> = [
  {
    arm: 'B0',
    title: 'B0 · One-Shot Baseline',
    subtitle: 'Single prompt + copybooks, zero retries',
    barColor: 'bg-[#C89D95]',
  },
  {
    arm: 'B1',
    title: 'B1 · Compiler Retry Baseline',
    subtitle: 'Same retry budget with javac error feedback only',
    barColor: 'bg-amber-300',
  },
  {
    arm: 'B2',
    title: 'B2 · CodeVouch Evidence Chain',
    subtitle: 'Stage 1 rules, semantic diff & bounded repair',
    barColor: 'bg-[#F5DABF]',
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
  const buckets: Record<BaselineArm, ArmSummary & { wallTimes: number[] }> = {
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
      if (
        p.verdict === 'mismatch' ||
        p.verdict === 'legacy_error' ||
        p.verdict === 'candidate_error'
      ) {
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
  onBackToOverview?: () => void;
  onOpenWorkspaceForArm?: (arm: BaselineArm) => void;
}

/**
 * View 4 — Benchmark Analytics (Baseline Showdown B0 vs B1 vs B2) styled in
 * the cohesive burgundy & warm-champagne design system while preserving honest
 * evaluation snapshot distinction and live API run aggregation.
 */
export function BaselineShowdownPanel({
  runs,
  isLoadingRuns,
  runsError,
  onRefreshRuns,
  onDismissError,
  onBackToOverview,
  onOpenWorkspaceForArm,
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
      {/* Analytics page header */}
      <section className="cv-view-enter flex flex-col gap-4 rounded-2xl border border-[#F5DABF]/15 bg-[#6C151E]/80 backdrop-blur-md p-5 shadow-lg shadow-black/20 sm:flex-row sm:items-center sm:justify-between">
        <div className="space-y-1.5">
          {onBackToOverview && (
            <button
              type="button"
              onClick={onBackToOverview}
              className="inline-flex items-center gap-1 text-xs font-medium text-[#E6C6BF] transition hover:text-[#FFF9F2]"
            >
              <ArrowLeft className="h-3.5 w-3.5" />
              Back to Overview
            </button>
          )}
          <div className="flex flex-wrap items-center gap-2.5">
            <BarChart3 className="h-5 w-5 text-[#F5DABF]" />
            <h1 className="font-serif text-2xl font-semibold tracking-tight text-[#FFF9F2]">
              Benchmark Analytics — Baseline Showdown (B0 vs. B1 vs. B2)
            </h1>
          </div>
          <p className="text-xs text-[#E6C6BF]">
            Compares observed parity, token usage, USD cost, median wall time, mutation kill rate,
            and failure logs across baseline arms.
          </p>
        </div>

        <button
          type="button"
          disabled={isLoadingRuns}
          onClick={onRefreshRuns}
          className="inline-flex w-fit items-center gap-1.5 rounded-lg bg-[#F5DABF] px-3.5 py-2 text-xs font-semibold text-[#4A0D15] shadow-sm transition hover:bg-[#FFEBD6] disabled:opacity-50"
        >
          <RefreshCw className={`h-3.5 w-3.5 ${isLoadingRuns ? 'animate-spin' : ''}`} />
          {isLoadingRuns ? 'Refreshing…' : 'Refresh Live Runs'}
        </button>
      </section>

      {/* Data provenance strip distinguishing snapshot vs live API vs pending */}
      <ScrollReveal direction="up" delayMs={80}>
        <section aria-label="Benchmark Data Provenance" className="grid grid-cols-1 gap-3 md:grid-cols-3">
        <div className="rounded-xl border border-[#F5DABF]/15 bg-[#560F16]/80 backdrop-blur-md p-4">
          <div className="flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-wider text-[#CFA69F]">
            <Database className="h-3.5 w-3.5 text-[#F5DABF]" />
            Live Backend Runs
          </div>
          <div className="mt-1 font-mono text-lg font-semibold text-[#FFF9F2]">
            {runs.length} run{runs.length === 1 ? '' : 's'}
          </div>
          <p className="mt-0.5 text-xs text-[#DFBDBA]">
            Aggregated directly from <code className="font-mono text-[#F5DABF]">GET /api/runs</code>.
          </p>
        </div>

        <div className="rounded-xl border border-[#F5DABF]/15 bg-[#560F16]/80 backdrop-blur-md p-4">
          <div className="flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-wider text-[#CFA69F]">
            <Clock className="h-3.5 w-3.5 text-amber-200" />
            Scored Benchmark Snapshot
          </div>
          <div className="mt-1 font-mono text-lg font-semibold text-amber-200">
            {EVAL_SNAPSHOT.scoredRunsRecorded} / {EVAL_SNAPSHOT.scoredRunsTarget} recorded
          </div>
          <p className="mt-0.5 text-xs text-[#DFBDBA]">
            From <code className="font-mono text-[#F5DABF]">eval/RESULTS_REMEDIATION.md</code> ({EVAL_SNAPSHOT.protocolNote})
          </p>
        </div>

        <div className="rounded-xl border border-[#F5DABF]/15 bg-[#560F16]/80 backdrop-blur-md p-4">
          <div className="flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-wider text-[#CFA69F]">
            <FlaskConical className="h-3.5 w-3.5 text-emerald-300" />
            Verified Mutation Snapshot
          </div>
          <div className="mt-1 font-mono text-lg font-semibold text-emerald-200">
            {mutationRun.cobolKilled}/{mutationRun.cobolTested} ({mutationRun.cobolKillRate})
          </div>
          <p className="mt-0.5 text-xs text-[#DFBDBA]">
            From <code className="font-mono text-[#F5DABF]">reports/runs/mutation-intcalc-001.jsonl</code>.
          </p>
        </div>
        </section>
      </ScrollReveal>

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
        className="flex items-start gap-3 rounded-xl border border-[#F5DABF]/25 bg-[#6C151E]/70 p-4 text-xs text-[#FFF9F2]"
      >
        <Clock className="mt-0.5 h-4 w-4 shrink-0 text-[#F5DABF]" />
        <div className="space-y-1">
          <p className="font-semibold">
            {hasLiveRuns
              ? `Showing ${runs.length} live run(s) from GET /api/runs (eval/RESULTS.md snapshot: ${EVAL_SNAPSHOT.scoredRunsRecorded}/${EVAL_SNAPSHOT.scoredRunsTarget} scored runs)`
              : `Pending Phase 4B live N=5 runs (${EVAL_SNAPSHOT.scoredRunsRecorded} of ${EVAL_SNAPSHOT.scoredRunsTarget} scored runs recorded)`}
          </p>
          <p className="text-[#E6C6BF]">
            No synthetic B0/B1/B2 scores are shown here. Execute runs in Verification Workspace or
            load live backend runs to populate baseline comparisons.
          </p>
        </div>
      </div>

      {/* Arm Comparison Cards */}
      <section aria-label="Baseline Arm Summary Cards" className="grid grid-cols-1 gap-4 md:grid-cols-3">
        {ARMS.map(({ arm, title, subtitle }, idx) => {
          const s = armSummaries[arm];
          const armDir = idx === 0 ? 'left' : idx === 2 ? 'right' : 'up';
          return (
            <ScrollReveal key={arm} direction={armDir} delayMs={idx * 100}>
              <article
                className="flex h-full flex-col justify-between gap-4 rounded-2xl border border-[#F5DABF]/15 bg-[#560F16]/80 backdrop-blur-md p-5 shadow-lg shadow-black/15 transition-all duration-300 hover:-translate-y-1 hover:border-[#F5DABF]/35"
              >
              <div className="space-y-3">
                <div className="flex items-start justify-between gap-2 border-b border-[#F5DABF]/15 pb-3">
                  <div>
                    <h2 className="text-sm font-semibold text-[#FFF9F2]">{title}</h2>
                    <p className="mt-0.5 text-xs text-[#DFBDBA]">{subtitle}</p>
                  </div>
                  <span
                    className={`shrink-0 rounded-full border px-2.5 py-0.5 font-mono text-[11px] font-medium ${
                      s.totalRuns > 0
                        ? 'border-emerald-400/35 bg-[#0F3D3A] text-emerald-200'
                        : 'border-amber-300/35 bg-[#5C2511] text-amber-200'
                    }`}
                  >
                    {s.totalRuns > 0 ? `${s.totalRuns} run${s.totalRuns === 1 ? '' : 's'}` : 'Pending'}
                  </span>
                </div>

                <dl className="grid grid-cols-2 gap-2.5 text-xs">
                  <div className="rounded-xl border border-[#F5DABF]/15 bg-[#3D0910] p-2.5">
                    <dt className="font-mono text-[10px] uppercase text-[#CFA69F]">Observed Parity</dt>
                    <dd className="mt-0.5 font-mono text-sm font-semibold text-[#FFF9F2]">
                      {s.parityPercent !== null
                        ? `${s.parityPercent}% (${s.parityMatched}/${s.parityTotal})`
                        : 'Unavailable'}
                    </dd>
                  </div>
                  <div className="rounded-xl border border-[#F5DABF]/15 bg-[#3D0910] p-2.5">
                    <dt className="font-mono text-[10px] uppercase text-[#CFA69F]">
                      Median Wall Time
                    </dt>
                    <dd className="mt-0.5 font-mono text-sm font-semibold text-[#FFF9F2]">
                      {s.medianWallMs !== null ? `${s.medianWallMs} ms` : 'Unavailable'}
                    </dd>
                  </div>
                  <div className="rounded-xl border border-[#F5DABF]/15 bg-[#3D0910] p-2.5">
                    <dt className="font-mono text-[10px] uppercase text-[#CFA69F]">Total Tokens</dt>
                    <dd className="mt-0.5 font-mono text-sm font-semibold text-[#FFF9F2]">
                      {s.totalRuns > 0 ? s.totalTokens.toLocaleString() : '0'}
                    </dd>
                  </div>
                  <div className="rounded-xl border border-[#F5DABF]/15 bg-[#3D0910] p-2.5">
                    <dt className="font-mono text-[10px] uppercase text-[#CFA69F]">
                      Est. Cost (USD)
                    </dt>
                    <dd className="mt-0.5 font-mono text-sm font-semibold text-[#FFF9F2]">
                      ${s.totalCostUsd}
                    </dd>
                  </div>
                </dl>
              </div>

              <div className="space-y-3 border-t border-[#F5DABF]/15 pt-3">
                <div className="flex items-center justify-between font-mono text-[11px] text-[#CFA69F]">
                  <span>Completed: {s.completedRuns}</span>
                  <span>Failed: {s.failedRuns}</span>
                  <span>Repairs: {s.totalRepairs}</span>
                </div>

                {onOpenWorkspaceForArm && (
                  <button
                    type="button"
                    onClick={() => onOpenWorkspaceForArm(arm)}
                    className="inline-flex w-full items-center justify-center gap-1.5 rounded-lg bg-[#F5DABF] px-3 py-2 text-xs font-semibold text-[#4A0D15] transition hover:bg-[#FFEBD6]"
                  >
                    <Play className="h-3 w-3" />
                    Configure {arm} in Workspace
                  </button>
                )}
              </div>
              </article>
            </ScrollReveal>
          );
        })}
      </section>

      {/* Comparison Charts */}
      <ScrollReveal direction="up" delayMs={80}>
        <section
          aria-label="Baseline Comparison Charts"
          className="flex flex-col gap-4 rounded-2xl border border-[#F5DABF]/15 bg-[#560F16]/80 backdrop-blur-md p-5 shadow-lg shadow-black/15"
        >
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h2 className="text-sm font-semibold text-[#FFF9F2]">
              Observed Arm Comparison Charts
            </h2>
            <p className="text-xs text-[#DFBDBA]">
              Computed strictly from live <code className="font-mono text-[#F5DABF]">GET /api/runs</code> responses.
            </p>
          </div>
          <span className="rounded-full border border-[#F5DABF]/20 bg-[#3D0910] px-2.5 py-0.5 font-mono text-[11px] text-[#E6C6BF]">
            Live dataset: {runs.length} run{runs.length === 1 ? '' : 's'}
          </span>
        </div>

        {!hasLiveRuns ? (
          <EmptyState
            title="Live benchmark data unavailable (0 runs returned)"
            description="No live B0, B1, or B2 runs have been returned by GET /api/runs yet. Charts populate automatically once verification runs are executed."
          />
        ) : (
          <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
            <div className="space-y-3 rounded-xl border border-[#F5DABF]/15 bg-[#3D0910] p-4">
              <div className="text-xs font-semibold text-[#FFF9F2]">Observed Parity (%)</div>
              {ARMS.map(({ arm, barColor }) => {
                const pct = armSummaries[arm].parityPercent;
                return (
                  <div key={`parity-${arm}`} className="space-y-1">
                    <div className="flex justify-between font-mono text-xs text-[#E6C6BF]">
                      <span className="font-semibold text-[#FFF9F2]">{arm}</span>
                      <span>{pct !== null ? `${pct}%` : 'N/A'}</span>
                    </div>
                    <div className="h-2.5 w-full overflow-hidden rounded-full bg-[#2E070C]">
                      <div
                        className={`h-full rounded-full transition-all ${barColor}`}
                        style={{ width: `${pct ?? 0}%` }}
                      />
                    </div>
                  </div>
                );
              })}
            </div>

            <div className="space-y-3 rounded-xl border border-[#F5DABF]/15 bg-[#3D0910] p-4">
              <div className="flex items-center gap-1.5 text-xs font-semibold text-[#FFF9F2]">
                <Coins className="h-3.5 w-3.5 text-amber-200" />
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
                    <div className="flex justify-between font-mono text-xs text-[#E6C6BF]">
                      <span className="font-semibold text-[#FFF9F2]">{arm}</span>
                      <span>
                        {s.totalTokens.toLocaleString()} tok · ${s.totalCostUsd}
                      </span>
                    </div>
                    <div className="h-2.5 w-full overflow-hidden rounded-full bg-[#2E070C]">
                      <div
                        className={`h-full rounded-full transition-all ${barColor}`}
                        style={{ width: `${widthPct}%` }}
                      />
                    </div>
                  </div>
                );
              })}
            </div>

            <div className="space-y-3 rounded-xl border border-[#F5DABF]/15 bg-[#3D0910] p-4">
              <div className="flex items-center gap-1.5 text-xs font-semibold text-[#FFF9F2]">
                <Clock className="h-3.5 w-3.5 text-[#F5DABF]" />
                <span>Median Wall Time (ms)</span>
              </div>
              {ARMS.map(({ arm, barColor }) => {
                const wall = armSummaries[arm].medianWallMs;
                const widthPct =
                  wall !== null && wall > 0 ? Math.max(4, Math.round((wall / maxWallMs) * 100)) : 0;
                return (
                  <div key={`wall-${arm}`} className="space-y-1">
                    <div className="flex justify-between font-mono text-xs text-[#E6C6BF]">
                      <span className="font-semibold text-[#FFF9F2]">{arm}</span>
                      <span>{wall !== null ? `${wall} ms` : 'N/A'}</span>
                    </div>
                    <div className="h-2.5 w-full overflow-hidden rounded-full bg-[#2E070C]">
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
      </ScrollReveal>

      {/* Verified Mutation Testing Results */}
      <ScrollReveal direction="up" delayMs={100}>
        <section
          aria-label="Verified Mutation Testing Results"
          className="flex flex-col gap-4 rounded-2xl border border-[#F5DABF]/15 bg-[#560F16]/80 backdrop-blur-md p-5 shadow-lg shadow-black/15"
        >
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2.5">
            <FlaskConical className="h-4 w-4 text-emerald-300" />
            <div>
              <h2 className="text-sm font-semibold text-[#FFF9F2]">
                Mutation Testing Results ({mutationRun.runId})
              </h2>
              <p className="text-xs text-[#DFBDBA]">
                Repository snapshot from <code className="font-mono text-[#F5DABF]">eval/RESULTS_REMEDIATION.md</code> and{' '}
                <code className="font-mono text-[#F5DABF]">reports/runs/remediation/rem-mutation-intcalc.jsonl</code>
              </p>
            </div>
          </div>

          <span className="inline-flex items-center gap-1 rounded-full border border-emerald-400/35 bg-[#0F3D3A] px-3 py-1 font-mono text-xs font-semibold text-emerald-200">
            <ShieldCheck className="h-3.5 w-3.5" />
            COBOL Kill Rate: {mutationRun.cobolKilled}/{mutationRun.cobolTested} (
            {mutationRun.cobolKillRate})
          </span>
        </div>

        <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
          <div className="rounded-xl border border-[#F5DABF]/15 bg-[#3D0910] p-3">
            <div className="font-mono text-[10px] uppercase text-[#CFA69F]">Module</div>
            <div className="mt-0.5 font-mono text-sm font-semibold text-[#FFF9F2]">
              {mutationRun.module}
            </div>
          </div>
          <div className="rounded-xl border border-[#F5DABF]/15 bg-[#3D0910] p-3">
            <div className="font-mono text-[10px] uppercase text-[#CFA69F]">
              COBOL Killed / Tested
            </div>
            <div className="mt-0.5 font-mono text-sm font-semibold text-emerald-200">
              {mutationRun.cobolKilled} / {mutationRun.cobolTested} (invalid:{' '}
              {mutationRun.cobolInvalid})
            </div>
          </div>
          <div className="rounded-xl border border-[#F5DABF]/15 bg-[#3D0910] p-3">
            <div className="font-mono text-[10px] uppercase text-[#CFA69F]">Fixture Cases</div>
            <div className="mt-0.5 font-mono text-sm font-semibold text-[#FFF9F2]">
              {mutationRun.cases} cases
            </div>
          </div>
          <div className="rounded-xl border border-[#F5DABF]/15 bg-[#3D0910] p-3">
            <div className="font-mono text-[10px] uppercase text-[#CFA69F]">Java PIT Kill Rate</div>
            <div className="mt-0.5 font-mono text-xs font-semibold text-amber-200">
              {mutationRun.javaKillRateLabel}
            </div>
          </div>
        </div>

        <div>
          <button
            type="button"
            onClick={() => setShowMutants((prev) => !prev)}
            className="inline-flex items-center gap-1.5 rounded-lg border border-[#F5DABF]/25 bg-[#560F16] px-3 py-1.5 text-xs font-medium text-[#FFF9F2] transition hover:bg-[#6C151E]"
          >
            {showMutants ? <ChevronUp className="h-3.5 w-3.5" /> : <ChevronDown className="h-3.5 w-3.5" />}
            {showMutants ? 'Hide' : 'Show'} {mutationRun.mutants.length} COBOL Mutants (M-001..M-018)
          </button>

          {showMutants && (
            <div className="mt-3 grid grid-cols-2 gap-2 sm:grid-cols-3 md:grid-cols-6">
              {mutationRun.mutants.map((item) => (
                <div
                  key={item.mutant}
                  className="rounded-lg border border-emerald-400/30 bg-[#0F3D3A]/80 px-2.5 py-2 font-mono text-[11px]"
                >
                  <div className="flex items-center justify-between text-emerald-200">
                    <span className="font-semibold">{item.mutant}</span>
                    <span>{item.outcome}</span>
                  </div>
                  <div className="mt-0.5 truncate text-[10px] text-emerald-100/75">
                    {item.killedBy}
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
        </section>
      </ScrollReveal>

      {/* Honest Failure Log */}
      <ScrollReveal direction="up" delayMs={120}>
        <section
          aria-label="Honest Failure Log"
          className="flex flex-col gap-3 rounded-2xl border border-[#F5DABF]/15 bg-[#560F16]/80 backdrop-blur-md p-5 shadow-lg shadow-black/15"
        >
        <div className="flex items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <AlertTriangle className="h-4 w-4 text-rose-300" />
            <h2 className="text-sm font-semibold text-[#FFF9F2]">Honest Failure Log</h2>
          </div>
          <span className="font-mono text-xs text-[#CFA69F]">
            {failureRows.length} event{failureRows.length === 1 ? '' : 's'}
          </span>
        </div>

        {failureRows.length === 0 ? (
          <p className="rounded-xl border border-[#F5DABF]/15 bg-[#3D0910] px-3.5 py-2.5 text-xs text-[#DFBDBA]">
            No live failures recorded yet (<code className="font-mono text-[#F5DABF]">eval/RESULTS.md</code> records
            0 of 30 scored runs).
          </p>
        ) : (
          <div className="overflow-x-auto rounded-xl border border-[#F5DABF]/15 bg-[#33080D]">
            <table className="w-full text-left font-mono text-xs">
              <thead className="border-b border-[#F5DABF]/15 bg-[#2A060A] text-[11px] uppercase text-[#CFA69F]">
                <tr>
                  <th className="px-3 py-2">Arm</th>
                  <th className="px-3 py-2">Module</th>
                  <th className="px-3 py-2">Run ID</th>
                  <th className="px-3 py-2">Failure Kind</th>
                  <th className="px-3 py-2">Detail</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#F5DABF]/10 text-[#FFF9F2]">
                {failureRows.map((row, idx) => (
                  <tr key={`${row.runId}-${row.kind}-${idx}`}>
                    <td className="px-3 py-2 font-semibold">{row.arm}</td>
                    <td className="px-3 py-2">{row.module}</td>
                    <td className="px-3 py-2 text-[#CFA69F]">{row.runId}</td>
                    <td className="px-3 py-2 font-medium text-rose-200">{row.kind}</td>
                    <td className="px-3 py-2 text-[#E6C6BF]">{row.detail}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
        </section>
      </ScrollReveal>
    </div>
  );
}

export default BaselineShowdownPanel;
