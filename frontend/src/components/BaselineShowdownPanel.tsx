'use client';

import { useMemo, useState, type ReactNode } from 'react';
import { Archive, ChevronDown, ChevronUp, Database, RefreshCw } from 'lucide-react';
import { FeatureStatusNote } from '@/components/FeatureStatusBadge';
import { EmptyState, InvalidInputState } from '@/components/WorkspaceStates';
import {
  EVAL_SNAPSHOT,
  type BaselineArmSnapshot,
  type MedMinMaxStat,
  type Stage2PredictionRecord,
} from '@/data/eval-snapshot';
import type { ParityResult, RunResponse } from '@/lib/api-types';
import { formatDuration, plural } from '@/lib/format';

type ModuleId = BaselineArmSnapshot['module'];

const MODULES: ModuleId[] = ['INTCALC', 'VALENGN'];

const ARM_DESCRIPTION: Record<BaselineArmSnapshot['arm'], string> = {
  B0: 'One prompt with copybooks, no retries',
  B1: 'Compiler errors fed back, same retry budget',
  B2: 'Rules, COBOL comparison, bounded repair',
};

const OUTCOME_LABEL: Record<Stage2PredictionRecord['outcome'], string> = {
  passed_first_time: 'Matched without repair',
  repaired: 'Matched after repair',
  escalated: 'Escalated to a human',
};

const FAILURE_LABEL: Record<string, string> = {
  compile_failed: 'Did not compile',
  repair_escalated: 'Repair escalated',
  run_failed: 'Run failed',
  mismatch: 'Output differs',
  legacy_error: 'COBOL error',
  candidate_error: 'Java error',
};

function formatInt(value: string): string {
  return Number(value).toLocaleString('en-US');
}

function formatCost(value: string): string {
  return `$${value}`;
}

function runParity(run: RunResponse): ParityResult[] {
  return run.parity_results && run.parity_results.length > 0
    ? run.parity_results
    : (run.changes ?? []).flatMap((change) => change.parity_results ?? []);
}

interface LiveRunRow {
  run: RunResponse;
  matched: number;
  compared: number;
  tokens: number;
  costMicros: number;
  modelMs: number;
}

function toLiveRow(run: RunResponse): LiveRunRow {
  const compared = runParity(run).filter((item) => item.verdict !== 'skipped');
  const ledger = run.token_ledger ?? [];
  return {
    run,
    matched: compared.filter((item) => item.verdict === 'match').length,
    compared: compared.length,
    tokens: ledger.reduce((sum, entry) => sum + entry.total_tokens, 0),
    costMicros: ledger.reduce((sum, entry) => {
      const cost = Number.parseFloat(entry.estimated_cost_usd);
      return Number.isFinite(cost) ? sum + Math.round(cost * 1_000_000) : sum;
    }, 0),
    modelMs: ledger.reduce((sum, entry) => sum + entry.latency_ms, 0),
  };
}

interface LiveFailureRow {
  runId: string;
  module: string;
  kind: string;
  detail: string;
}

function collectLiveFailures(runs: RunResponse[]): LiveFailureRow[] {
  return runs.flatMap((run) => {
    const base = { runId: run.run_id, module: run.module };
    const rows: LiveFailureRow[] = runParity(run)
      .filter((item) => item.verdict !== 'match' && item.verdict !== 'skipped')
      .map((item) => ({
        ...base,
        kind: item.verdict,
        detail: `${item.case_id} on ${item.channel}: ${plural(item.diffs?.length ?? 0, 'difference')}`,
      }));
    if (run.status === 'failed') {
      rows.unshift({
        ...base,
        kind: 'run_failed',
        detail: `Stopped after ${plural(run.repair_attempts ?? 0, 'repair attempt')}`,
      });
    }
    return rows;
  });
}

const TH = 'px-4 py-2.5 text-left align-bottom text-xs font-normal text-ash';
const TD = 'px-4 py-3 align-top';

function TableFrame({ minWidth, children }: { minWidth: string; children: ReactNode }) {
  return (
    <div className="overflow-x-auto border border-bone/15 bg-panel">
      <table className={`w-full text-sm ${minWidth}`}>{children}</table>
    </div>
  );
}

/** Median with its recorded range; the bar compares medians within one module only. */
function StatCell({
  stat,
  max,
  format,
}: {
  stat: MedMinMaxStat;
  max: number;
  format: (value: string) => string;
}) {
  const share = max > 0 ? (Number(stat.median) / max) * 100 : 0;
  return (
    <td className={`${TD} whitespace-nowrap`}>
      <span className="block font-mono text-bone">{format(stat.median)}</span>
      <span aria-hidden="true" className="mt-1.5 block h-1 w-full bg-bone/10">
        <span className="block h-full bg-bone/60" style={{ width: `${share}%` }} />
      </span>
      <span className="mt-1 block font-mono text-[11px] text-ash">
        {stat.min === stat.max
          ? 'same in every run'
          : `${format(stat.min)} to ${format(stat.max)}`}
      </span>
    </td>
  );
}

function RecordedModuleTable({ module }: { module: ModuleId }) {
  const rows = EVAL_SNAPSHOT.baselineRuns.filter((row) => row.module === module);
  const maxOf = (pick: (row: BaselineArmSnapshot) => MedMinMaxStat) =>
    Math.max(...rows.map((row) => Number(pick(row).median)));
  const maxWall = maxOf((row) => row.wallTimeMs);
  const maxPrompt = maxOf((row) => row.promptTokens);
  const maxCompletion = maxOf((row) => row.completionTokens);
  const maxCost = maxOf((row) => row.costUsd);

  return (
    <section aria-label={`${module} recorded results`} className="space-y-3">
      <h3 className="font-display text-xl font-bold text-bone">{module}</h3>
      <TableFrame minWidth="min-w-[64rem]">
        <thead className="border-b border-bone/15 bg-well">
          <tr>
            <th scope="col" className={TH}>Arm</th>
            <th scope="col" className={TH}>Compiled and ran</th>
            <th scope="col" className={TH}>Held-out matches</th>
            <th scope="col" className={TH}>Retries</th>
            <th scope="col" className={TH}>Run time</th>
            <th scope="col" className={TH}>Prompt tokens</th>
            <th scope="col" className={TH}>Completion tokens</th>
            <th scope="col" className={TH}>List-price cost</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-bone/10">
          {rows.map((row) => {
            const matchedAll = Number(row.heldoutMatched.min) === row.heldoutTotal;
            return (
              <tr key={row.arm}>
                <th scope="row" className={`${TD} w-56 text-left font-normal`}>
                  <span className="font-mono text-base font-semibold text-bone">{row.arm}</span>
                  <span className="mt-0.5 block text-xs leading-relaxed text-ash">
                    {ARM_DESCRIPTION[row.arm]}
                  </span>
                </th>
                <td
                  className={`${TD} whitespace-nowrap font-mono ${row.passed === row.runs ? 'text-bone' : 'text-signal'}`}
                >
                  {row.passed} of {row.runs}
                </td>
                <td className={`${TD} whitespace-nowrap`}>
                  <span className={`font-mono ${matchedAll ? 'text-phosphor' : 'text-sodium'}`}>
                    {row.heldoutMatched.median} of {row.heldoutTotal}
                  </span>
                  <span className="mt-1 block font-mono text-[11px] text-ash">
                    {row.heldoutMatched.min === row.heldoutMatched.max
                      ? 'same in every run'
                      : `${row.heldoutMatched.min} to ${row.heldoutMatched.max}`}
                  </span>
                </td>
                <td className={`${TD} whitespace-nowrap`}>
                  <span className="font-mono text-bone">{row.retryCount.median}</span>
                  {row.retryCount.min !== row.retryCount.max && (
                    <span className="mt-1 block font-mono text-[11px] text-ash">
                      {row.retryCount.min} to {row.retryCount.max}
                    </span>
                  )}
                </td>
                <StatCell
                  stat={row.wallTimeMs}
                  max={maxWall}
                  format={(value) => formatDuration(Number(value))}
                />
                <StatCell stat={row.promptTokens} max={maxPrompt} format={formatInt} />
                <StatCell stat={row.completionTokens} max={maxCompletion} format={formatInt} />
                <StatCell stat={row.costUsd} max={maxCost} format={formatCost} />
              </tr>
            );
          })}
        </tbody>
      </TableFrame>
    </section>
  );
}

function DatasetHeading({
  id,
  kind,
  title,
  children,
  action,
}: {
  id: string;
  kind: 'recorded' | 'live';
  title: string;
  children: ReactNode;
  action?: ReactNode;
}) {
  const isRecorded = kind === 'recorded';
  const Icon = isRecorded ? Archive : Database;
  return (
    <div
      className={`flex flex-col gap-4 border-l-4 p-5 sm:flex-row sm:items-start sm:justify-between ${
        isRecorded ? 'border-bone bg-bone/10' : 'border-cobalt bg-cobalt/10'
      }`}
    >
      <div className="max-w-3xl">
        <p
          className={`flex items-center gap-2 text-xs font-semibold ${isRecorded ? 'text-bone' : 'text-cobalt'}`}
        >
          <Icon aria-hidden="true" className="h-4 w-4" />
          {isRecorded ? 'Fixed snapshot in the repository' : 'Live from this backend'}
        </p>
        <h2 id={id} className="mt-1.5 font-display text-3xl font-bold text-bone">
          {title}
        </h2>
        <div className="mt-2 text-sm leading-relaxed text-sand">{children}</div>
      </div>
      {action}
    </div>
  );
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
 * View 4 — Benchmark Analytics. The recorded N=5 suite and the live database runs are
 * different experiments, so they are shown as two datasets and no figure combines them.
 */
export function BaselineShowdownPanel({
  runs,
  isLoadingRuns,
  runsError,
  onRefreshRuns,
  onDismissError,
}: BaselineShowdownPanelProps) {
  const [showMutants, setShowMutants] = useState(false);

  const liveRows = useMemo(() => runs.map(toLiveRow), [runs]);
  const liveFailures = useMemo(() => collectLiveFailures(runs), [runs]);
  const { mutationRun } = EVAL_SNAPSHOT;

  return (
    <div className="cv-view-enter flex flex-col gap-16">
      <header>
        <h1 className="font-display text-4xl font-bold text-bone sm:text-5xl">
          Benchmark analytics
        </h1>
        <p className="mt-3 max-w-2xl text-base leading-relaxed text-sand">
          This page holds two separate datasets. They ran under different conditions, so no figure
          here combines them.
        </p>
        <nav aria-label="Datasets" className="mt-5 flex flex-wrap gap-3 text-sm font-medium">
          <a
            href="#recorded-benchmark"
            className="inline-flex min-h-11 items-center gap-2 border border-bone/40 px-4 text-bone transition-colors hover:bg-bone/10"
          >
            <Archive aria-hidden="true" className="h-4 w-4" />
            Repository benchmark baseline, {EVAL_SNAPSHOT.scoredRunsRecorded} runs
          </a>
          <a
            href="#live-runs"
            className="inline-flex min-h-11 items-center gap-2 border border-cobalt/50 px-4 text-cobalt transition-colors hover:bg-cobalt/10"
          >
            <Database aria-hidden="true" className="h-4 w-4" />
            Live database runs, {plural(runs.length, 'run')}
          </a>
        </nav>
      </header>

      {/* Dataset 1: recorded suite */}
      <section aria-labelledby="recorded-benchmark" className="scroll-mt-20 space-y-8">
        <DatasetHeading
          id="recorded-benchmark"
          kind="recorded"
          title="Repository Benchmark Baseline"
        >
          <p>
            {EVAL_SNAPSHOT.scoredRunsRecorded} of {EVAL_SNAPSHOT.scoredRunsTarget} scored runs: 5
            for each arm on each module. Large figures are medians, with the recorded range below.
            The suite used {formatInt(String(EVAL_SNAPSHOT.totalPromptTokens))} prompt and{' '}
            {formatInt(String(EVAL_SNAPSHOT.totalCompletionTokens))} completion tokens, a
            list-price equivalent of {EVAL_SNAPSHOT.totalCostUsd}.
          </p>
          <p className="mt-2 text-xs text-ash">
            Source:{' '}
            <code className="break-all font-mono text-sand">eval/RESULTS_FINAL_REMEDIATION.md</code>
            . It used fixed Stage 2 inputs, not generated ones.
          </p>
        </DatasetHeading>

        <p className="max-w-3xl text-sm leading-relaxed text-sand">
          <strong className="font-semibold text-bone">Compiling is not the same as matching.</strong>{' '}
          &ldquo;Compiled and ran&rdquo; says only that the Java executed. &ldquo;Held-out
          matches&rdquo; counts inputs the repair loop never saw where Java produced the same output
          as COBOL.
        </p>

        {MODULES.map((module) => (
          <RecordedModuleTable key={module} module={module} />
        ))}

        <section aria-labelledby="recorded-failures" className="space-y-3">
          <h3 id="recorded-failures" className="font-display text-xl font-bold text-bone">
            Recorded failures
          </h3>
          <TableFrame minWidth="min-w-[48rem]">
            <thead className="border-b border-bone/15 bg-well">
              <tr>
                <th scope="col" className={TH}>Arm</th>
                <th scope="col" className={TH}>Outcome</th>
                <th scope="col" className={TH}>Runs</th>
                <th scope="col" className={TH}>Detail</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-bone/10">
              {EVAL_SNAPSHOT.failures.map((group) => (
                <tr key={`${group.arm}-${group.status}`}>
                  <th scope="row" className={`${TD} whitespace-nowrap text-left font-normal`}>
                    <span className="font-mono font-semibold text-bone">{group.arm}</span>{' '}
                    <span className="text-xs text-ash">{group.module}</span>
                  </th>
                  <td className={`${TD} whitespace-nowrap text-signal`}>
                    {FAILURE_LABEL[group.status]}
                  </td>
                  <td className={`${TD} font-mono text-xs leading-relaxed text-sand`}>
                    {group.runIds.map((runId) => (
                      <span key={runId} className="block whitespace-nowrap">
                        {runId}
                      </span>
                    ))}
                  </td>
                  <td className={`${TD} text-sm leading-relaxed text-sand`}>{group.detail}</td>
                </tr>
              ))}
            </tbody>
          </TableFrame>
        </section>

        <section aria-labelledby="recorded-predictions" className="space-y-3">
          <h3 id="recorded-predictions" className="font-display text-xl font-bold text-bone">
            Stage 2 predictions beside final parity
          </h3>
          <FeatureStatusNote feature="stage2Predictions" />
          <FeatureStatusNote feature="intcalcParity" />
          <TableFrame minWidth="min-w-[48rem]">
            <thead className="border-b border-bone/15 bg-well">
              <tr>
                <th scope="col" className={TH}>B2 run</th>
                <th scope="col" className={TH}>Predictions matching COBOL</th>
                <th scope="col" className={TH}>Java matching COBOL, held-out</th>
                <th scope="col" className={TH}>Repairs</th>
                <th scope="col" className={TH}>Outcome</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-bone/10">
              {EVAL_SNAPSHOT.stage2Predictions.map((row) => (
                <tr key={row.runId}>
                  <th
                    scope="row"
                    className="whitespace-nowrap px-4 py-2 text-left font-mono text-xs font-normal text-bone"
                  >
                    {row.runId}
                  </th>
                  <td className="px-4 py-2 font-mono text-sand">
                    {row.predicted} of {row.cases}
                  </td>
                  <td
                    className={`px-4 py-2 font-mono ${
                      row.heldoutMatched === row.heldoutTotal ? 'text-phosphor' : 'text-signal'
                    }`}
                  >
                    {row.heldoutMatched} of {row.heldoutTotal}
                  </td>
                  <td className="px-4 py-2 font-mono text-sand">{row.repairs}</td>
                  <td
                    className={`px-4 py-2 ${row.outcome === 'escalated' ? 'text-signal' : 'text-sand'}`}
                  >
                    {OUTCOME_LABEL[row.outcome]}
                  </td>
                </tr>
              ))}
            </tbody>
          </TableFrame>
        </section>

        <section aria-labelledby="recorded-mutation" className="space-y-3">
          <h3 id="recorded-mutation" className="font-display text-xl font-bold text-bone">
            Mutation testing
          </h3>
          <p className="max-w-3xl text-sm leading-relaxed text-sand">
            Small faults are planted in the code to see whether the tests notice. The Java kill rate
            is well below the COBOL one, so many planted Java faults went undetected.
          </p>
          <div className="grid gap-4 lg:grid-cols-2">
            {EVAL_SNAPSHOT.mutationByModule.map((row) => (
              <article key={row.module} className="min-w-0 border border-bone/15 bg-panel p-5">
                <div className="flex flex-wrap items-baseline justify-between gap-2">
                  <h4 className="text-base font-semibold text-bone">{row.module}</h4>
                  <span className="font-mono text-xs text-ash">{plural(row.cases, 'test case')}</span>
                </div>
                <dl className="mt-4 space-y-4">
                  {[
                    {
                      label: 'COBOL faults detected',
                      killed: row.cobolKilled,
                      tested: row.cobolTested,
                      bar: 'bg-phosphor',
                      note:
                        row.cobolInvalid === 0
                          ? 'No invalid mutants'
                          : `${plural(row.cobolInvalid, 'invalid mutant')} excluded`,
                    },
                    {
                      label: 'Java faults detected (PIT)',
                      killed: row.javaKilled,
                      tested: row.javaTested,
                      bar: 'bg-cobalt',
                      note: `${row.javaSurvived} survived, ${row.javaNoCoverage} never executed`,
                    },
                  ].map((item) => (
                    <div key={item.label}>
                      <div className="flex flex-wrap items-baseline justify-between gap-x-3">
                        <dt className="text-sm text-sand">{item.label}</dt>
                        <dd className="font-mono text-sm text-bone">
                          {item.killed} of {item.tested}
                          <span className="ml-2 text-ash">
                            {((item.killed / item.tested) * 100).toFixed(1)}%
                          </span>
                        </dd>
                      </div>
                      <div aria-hidden="true" className="mt-1.5 h-1.5 bg-bone/10">
                        <div
                          className={`h-full ${item.bar}`}
                          style={{ width: `${(item.killed / item.tested) * 100}%` }}
                        />
                      </div>
                      <p className="mt-1 text-xs text-ash">{item.note}</p>
                    </div>
                  ))}
                </dl>
                <p className="mt-4 break-words border-t border-bone/10 pt-3 text-xs leading-relaxed text-ash">
                  PIT operators:{' '}
                  <span className="font-mono">{row.javaMutators.split(',').join(', ')}</span>
                </p>
              </article>
            ))}
          </div>

          <button
            type="button"
            aria-expanded={showMutants}
            onClick={() => setShowMutants((prev) => !prev)}
            className="inline-flex min-h-10 items-center gap-1.5 border border-bone/25 bg-panel px-3 text-xs font-medium text-bone transition-colors hover:bg-raised"
          >
            {showMutants ? (
              <ChevronUp aria-hidden="true" className="h-3.5 w-3.5" />
            ) : (
              <ChevronDown aria-hidden="true" className="h-3.5 w-3.5" />
            )}
            {showMutants ? 'Hide' : 'Show'} the {plural(mutationRun.mutants.length, 'INTCALC COBOL mutant')}
          </button>
          {showMutants && (
            <ul className="grid grid-cols-2 gap-px border border-bone/15 bg-bone/15 sm:grid-cols-3 lg:grid-cols-6">
              {mutationRun.mutants.map((item) => (
                <li key={item.mutant} className="min-w-0 bg-panel px-3 py-2 font-mono text-[11px]">
                  <span className="flex justify-between gap-2 text-bone">
                    {item.mutant}
                    <span className="text-phosphor">{item.outcome}</span>
                  </span>
                  <span className="mt-0.5 block break-words text-ash">{item.killedBy}</span>
                </li>
              ))}
            </ul>
          )}
        </section>
      </section>

      {/* Dataset 2: live database */}
      <section aria-labelledby="live-runs" className="scroll-mt-20 space-y-6">
        <DatasetHeading
          id="live-runs"
          kind="live"
          title="Live Database Runs"
          action={
            <button
              type="button"
              disabled={isLoadingRuns}
              onClick={onRefreshRuns}
              className="inline-flex min-h-10 w-fit shrink-0 items-center gap-1.5 border border-cobalt/50 px-3.5 text-xs font-semibold text-cobalt transition-colors hover:bg-cobalt/15 disabled:opacity-50"
            >
              <RefreshCw
                aria-hidden="true"
                className={`h-3.5 w-3.5 ${isLoadingRuns ? 'animate-spin' : ''}`}
              />
              {isLoadingRuns ? 'Refreshing…' : 'Refresh live runs'}
            </button>
          }
        >
          <p>
            Every run saved by this installation, read from{' '}
            <code className="font-mono text-xs text-bone">GET /api/runs</code>. Some may predate
            later fixes. Matches here include inputs the repair loop could see, so do not read them
            against the held-out figures above.
          </p>
        </DatasetHeading>

        <FeatureStatusNote feature="liveBaselineArm" />

        {runsError && (
          <InvalidInputState
            status={runsError.status}
            code={runsError.code}
            message={runsError.message}
            retryable={runsError.retryable}
            attempt={runsError.attempt}
            rawDetail={runsError.rawDetail}
            onRetry={onRefreshRuns}
            retryLabel="Retry loading runs"
            onReset={onDismissError}
            resetLabel="Dismiss"
          />
        )}

        {liveRows.length === 0 ? (
          !runsError && (
            <EmptyState
              title={isLoadingRuns ? 'Loading live runs…' : 'No live runs saved yet'}
              description="Run a module in the Verification Workspace to record one. The repository benchmark above does not depend on this."
            />
          )
        ) : (
          <TableFrame minWidth="min-w-[64rem]">
            <thead className="border-b border-bone/15 bg-well">
              <tr>
                <th scope="col" className={TH}>Run</th>
                <th scope="col" className={TH}>Started</th>
                <th scope="col" className={TH}>Module</th>
                <th scope="col" className={TH}>Arm label</th>
                <th scope="col" className={TH}>Status</th>
                <th scope="col" className={TH}>All inputs matched</th>
                <th scope="col" className={TH}>Repairs</th>
                <th scope="col" className={TH}>Model time</th>
                <th scope="col" className={TH}>Tokens</th>
                <th scope="col" className={TH}>List-price cost</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-bone/10 whitespace-nowrap font-mono text-xs text-sand">
              {liveRows.map(({ run, matched, compared, tokens, costMicros, modelMs }) => (
                <tr key={run.run_id}>
                  <th scope="row" title={run.run_id} className={`${TD} text-left font-normal text-bone`}>
                    {run.run_id.slice(0, 8)}
                  </th>
                  <td className={`${TD} font-sans`}>{new Date(run.created_at).toLocaleString()}</td>
                  <td className={`${TD} text-bone`}>{run.module}</td>
                  <td className={TD}>{run.baseline}</td>
                  <td className={TD}>{run.status}</td>
                  <td
                    className={`${TD} ${
                      compared === 0 ? 'text-ash' : matched === compared ? 'text-phosphor' : 'text-sodium'
                    }`}
                  >
                    {compared === 0 ? 'None compared' : `${matched} of ${compared}`}
                  </td>
                  <td className={TD}>{run.repair_attempts ?? 0}</td>
                  <td className={TD}>{modelMs > 0 ? formatDuration(modelMs) : 'None'}</td>
                  <td className={TD}>{tokens.toLocaleString('en-US')}</td>
                  <td className={TD}>${(costMicros / 1_000_000).toFixed(6)}</td>
                </tr>
              ))}
            </tbody>
          </TableFrame>
        )}

        {liveRows.length > 0 && (
          <section aria-labelledby="live-failures" className="space-y-3">
            <h3 id="live-failures" className="font-display text-xl font-bold text-bone">
              Live failures
            </h3>
            {liveFailures.length === 0 ? (
              <p className="text-sm text-sand">No saved run reports a failed or differing result.</p>
            ) : (
              <TableFrame minWidth="min-w-[44rem]">
                <thead className="border-b border-bone/15 bg-well">
                  <tr>
                    <th scope="col" className={TH}>Run</th>
                    <th scope="col" className={TH}>Module</th>
                    <th scope="col" className={TH}>Outcome</th>
                    <th scope="col" className={TH}>Detail</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-bone/10">
                  {liveFailures.map((row, idx) => (
                    <tr key={`${row.runId}-${idx}`}>
                      <th
                        scope="row"
                        title={row.runId}
                        className={`${TD} text-left font-mono text-xs font-normal text-bone`}
                      >
                        {row.runId.slice(0, 8)}
                      </th>
                      <td className={`${TD} font-mono text-xs text-sand`}>{row.module}</td>
                      <td className={`${TD} text-signal`}>{FAILURE_LABEL[row.kind] ?? row.kind}</td>
                      <td className={`${TD} text-sand`}>{row.detail}</td>
                    </tr>
                  ))}
                </tbody>
              </TableFrame>
            )}
          </section>
        )}
      </section>
    </div>
  );
}

export default BaselineShowdownPanel;
