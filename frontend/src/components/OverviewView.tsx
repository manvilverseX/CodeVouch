'use client';

import { ArrowRight, RefreshCw } from 'lucide-react';
import ApiEndpointBadge from '@/components/ApiEndpointBadge';
import { FeatureStatusBadge } from '@/components/FeatureStatusBadge';
import type { WorkspaceView } from '@/components/TopNavHeader';
import { EmptyState, InvalidInputState, LoadingState } from '@/components/WorkspaceStates';
import { EVAL_SNAPSHOT } from '@/data/eval-snapshot';
import type { FeatureId } from '@/data/feature-status';
import { BUNDLED_COBOL_SAMPLES, type SampleModuleId } from '@/data/mock-samples';
import { PROJECT_INFO, WORKFLOW_STAGES } from '@/data/project-info';
import type { RunResponse } from '@/lib/api-types';
import { plural } from '@/lib/format';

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
  { kind: string; points: string[]; feature: FeatureId }
> = {
  VALENGN: {
    kind: 'Validation engine',
    points: ['Callable subprogram with a LINKAGE interface', 'Account, date, amount, and Luhn checks'],
    feature: 'valengnParity',
  },
  INTCALC: {
    kind: 'Interest accrual batch',
    points: [
      'COMP-3 packed decimals with ACT/360 and ACT/365 day counts',
      'A source comment that disagrees with the rounding the code performs',
    ],
    feature: 'intcalcParity',
  },
};

const RECORDED_INTCALC = EVAL_SNAPSHOT.baselineRuns.filter((row) => row.module === 'INTCALC');

const ARM_DESCRIPTION: Record<RunResponse['baseline'], string> = {
  B0: 'One prompt, no retries',
  B1: 'Compiler errors fed back',
  B2: 'CodeVouch evidence chain',
};

function runStatusBadge(status: RunResponse['status']): string {
  switch (status) {
    case 'completed':
      return 'border-phosphor/35 bg-ok-bg text-phosphor';
    case 'failed':
      return 'border-signal/45 bg-err-bg text-signal';
    case 'running':
      return 'border-cobalt/45 bg-cobalt/10 text-cobalt';
    case 'pending':
    default:
      return 'border-sodium/45 bg-warn-bg text-sodium';
  }
}

/** Why the product exists, in recorded numbers: what compiled against what matched COBOL. */
function RecordedIntcalcExhibit({ onOpen }: { onOpen: () => void }) {
  return (
    <figure className="cv-corners relative border border-bone/15 bg-panel/95 p-5 sm:p-6">
      <figcaption>
        <p className="text-sm font-semibold text-bone">INTCALC: compiled against matched</p>
        <p className="mt-1 text-xs text-ash">
          Recorded benchmark result, 5 runs per arm. Not live data.
        </p>
      </figcaption>
      <table className="mt-4 w-full text-left text-sm">
        <thead className="text-xs text-ash">
          <tr className="border-b border-bone/15">
            <th scope="col" className="pb-2 font-normal">
              Arm
            </th>
            <th scope="col" className="pb-2 font-normal">
              Compiled and ran
            </th>
            <th scope="col" className="pb-2 font-normal">
              Held-out matches, median
            </th>
          </tr>
        </thead>
        <tbody className="divide-y divide-bone/10">
          {RECORDED_INTCALC.map((row) => {
            const matched = Number(row.heldoutMatched.median);
            return (
              <tr key={row.arm}>
                <th scope="row" className="py-3 pr-3 align-top font-normal">
                  <span className="font-mono font-semibold text-bone">{row.arm}</span>
                  <span className="block text-xs text-ash">{ARM_DESCRIPTION[row.arm]}</span>
                </th>
                <td className="py-3 pr-3 align-top font-mono text-bone">
                  {row.passed} of {row.runs}
                </td>
                <td className="py-3 align-top">
                  <span className="flex items-center gap-2.5 font-mono text-bone">
                    <span aria-hidden="true" className="flex gap-1">
                      {Array.from({ length: row.heldoutTotal }, (_, i) => (
                        <span
                          key={i}
                          className={`h-3 w-3 border ${
                            i < matched ? 'border-phosphor bg-phosphor' : 'border-sodium'
                          }`}
                        />
                      ))}
                    </span>
                    {row.heldoutMatched.median} of {row.heldoutTotal}
                  </span>
                  {row.heldoutMatched.min !== row.heldoutMatched.max && (
                    <span className="mt-1 block text-xs text-sodium">
                      Ranged from {row.heldoutMatched.min} to {row.heldoutMatched.max}
                    </span>
                  )}
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
      <button
        type="button"
        onClick={onOpen}
        className="mt-4 inline-flex items-center gap-1.5 text-sm font-medium text-phosphor underline decoration-phosphor/40 underline-offset-4 hover:decoration-phosphor"
      >
        See every arm and failure
        <ArrowRight aria-hidden="true" className="h-4 w-4" />
      </button>
    </figure>
  );
}

/** View 1 — what CodeVouch does, the recorded reason it matters, modules, and persisted runs. */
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
    <div className="cv-view-enter">
      <div className="mx-auto flex max-w-7xl flex-col gap-14 px-4 pb-16 pt-10 sm:px-6 lg:pt-14">
        <section className="grid gap-10 lg:grid-cols-[minmax(0,1.1fr)_minmax(0,1fr)] lg:items-center">
          <div>
            <h1 className="cv-hero font-display text-5xl font-bold uppercase leading-[0.95] text-bone sm:text-7xl">
              It compiles.
              <br />
              <span className="text-phosphor">Does it match?</span>
            </h1>
            <p className="mt-6 max-w-xl cv-note text-sand">
              {PROJECT_INFO.summary}
            </p>
            <div className="mt-8 flex flex-wrap items-center gap-3">
              <button
                type="button"
                onClick={onStartNewVerification}
                className="inline-flex min-h-11 items-center gap-2 bg-phosphor px-5 py-2.5 text-sm font-semibold text-void transition-colors hover:bg-bone"
              >
                Open the workspace
                <ArrowRight aria-hidden="true" className="h-4 w-4" />
              </button>
              <button
                type="button"
                onClick={() => onNavigate('about')}
                className="inline-flex min-h-11 items-center border border-bone/30 px-5 py-2.5 text-sm font-medium text-bone transition-colors hover:border-bone hover:bg-panel"
              >
                About the team
              </button>
            </div>
          </div>
          <RecordedIntcalcExhibit onOpen={() => onNavigate('analytics')} />
        </section>

        <section aria-label="How a run works">
          <ol className="grid gap-px border border-bone/15 bg-bone/15 md:grid-cols-3">
            {WORKFLOW_STAGES.map((stage) => (
              <li key={stage.step} className="flex gap-4 bg-void p-5">
                <span className="font-display text-3xl font-bold leading-none text-phosphor">
                  {stage.step}
                </span>
                <div>
                  <h2 className="text-sm font-semibold text-bone">{stage.title}</h2>
                  <p className="mt-1 text-sm leading-relaxed text-sand">{stage.description}</p>
                </div>
              </li>
            ))}
          </ol>
        </section>

        <section aria-labelledby="overview-modules">
          <h2 id="overview-modules" className="font-display text-2xl font-bold text-bone">
            COBOL modules
          </h2>
          <p className="mt-1 text-sm text-sand">
            Verifying a module starts a live run, which calls Gemini and both sandboxes.
          </p>

          <div className="mt-5 grid gap-4 md:grid-cols-2">
            {MODULE_ORDER.map((moduleId) => {
              const sample = BUNDLED_COBOL_SAMPLES[moduleId];
              const meta = MODULE_DETAILS[moduleId];
              const linesCount = sample.source.split(/\r?\n/).length;
              return (
                <article
                  key={moduleId}
                  className={`flex flex-col gap-5 border bg-panel p-5 sm:p-6 ${
                    selectedModule === moduleId ? 'border-phosphor/50' : 'border-bone/15'
                  }`}
                >
                  <div>
                    <div className="flex flex-wrap items-start justify-between gap-2">
                      <h3 className="font-display text-3xl font-bold text-bone">{moduleId}</h3>
                      <FeatureStatusBadge feature={meta.feature} />
                    </div>
                    <p className="mt-1 text-sm text-ash">
                      {meta.kind}, {plural(linesCount, 'line')}, with{' '}
                      <span className="font-mono text-xs">{sample.copybooks.join(', ')}</span>
                    </p>
                    <ul className="mt-4 space-y-1.5 text-sm leading-relaxed text-sand">
                      {meta.points.map((point) => (
                        <li key={point}>{point}</li>
                      ))}
                    </ul>
                  </div>
                  <div className="mt-auto flex flex-wrap items-center gap-3">
                    <button
                      type="button"
                      disabled={isExecuting}
                      onClick={() => onStartModuleVerification(moduleId)}
                      className="inline-flex min-h-10 items-center gap-2 bg-bone px-4 py-2 text-sm font-semibold text-void transition-colors hover:bg-white disabled:cursor-not-allowed disabled:opacity-50"
                    >
                      Verify {moduleId}
                      <ArrowRight aria-hidden="true" className="h-4 w-4" />
                    </button>
                    <button
                      type="button"
                      disabled={isExecuting}
                      onClick={() => onOpenModuleWorkspace(moduleId)}
                      className="min-h-10 px-2 text-sm font-medium text-sand underline decoration-bone/30 underline-offset-4 hover:text-bone disabled:opacity-50"
                    >
                      Inspect source
                    </button>
                  </div>
                </article>
              );
            })}
          </div>
        </section>

        <section aria-labelledby="overview-runs" className="space-y-4">
          <div className="flex flex-wrap items-end justify-between gap-3">
            <div>
              <h2 id="overview-runs" className="font-display text-2xl font-bold text-bone">
                Saved runs
              </h2>
              <p className="mt-1 text-sm text-sand">
                Read live from <code className="font-mono text-xs">GET /api/runs</code>. Older runs
                may predate later fixes.
              </p>
            </div>
            <button
              type="button"
              disabled={isLoadingRuns}
              onClick={onRefreshRuns}
              className="inline-flex items-center gap-1.5 border border-bone/25 bg-panel px-3 py-2 text-xs font-medium text-bone transition-colors hover:bg-raised disabled:opacity-50"
            >
              <RefreshCw
                aria-hidden="true"
                className={`h-3.5 w-3.5 ${isLoadingRuns ? 'animate-spin' : ''}`}
              />
              {isLoadingRuns ? 'Refreshing…' : 'Refresh runs'}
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
              retryLabel="Retry loading runs"
              onReset={onDismissRunsError}
              resetLabel="Dismiss"
            />
          )}

          {isLoadingRuns && runs.length === 0 ? (
            <LoadingState
              title="Loading saved runs…"
              description="Reading runs from the backend API."
            />
          ) : runs.length === 0 ? (
            !runsError && (
              <EmptyState
                title="No saved runs yet"
                description="Verify VALENGN or INTCALC above to record the first one."
              />
            )
          ) : (
            <div className="relative overflow-x-auto border border-bone/15 bg-panel">
              <table className="w-full min-w-[46rem] text-left text-sm">
                <thead className="border-b border-bone/15 bg-well text-xs text-ash">
                  <tr>
                    <th scope="col" className="px-4 py-3 font-normal">Module</th>
                    <th scope="col" className="px-4 py-3 font-normal">Run</th>
                    <th scope="col" className="px-4 py-3 font-normal">Started</th>
                    <th scope="col" className="px-4 py-3 font-normal">Status</th>
                    <th scope="col" className="px-4 py-3 font-normal">Evidence</th>
                    <th scope="col" className="px-4 py-3">
                      <span className="sr-only">Action</span>
                    </th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-bone/10">
                  {runs.slice(0, 8).map((item) => {
                    const parityCount =
                      item.parity_results?.length ??
                      (item.changes ?? []).reduce(
                        (sum, c) => sum + (c.parity_results?.length ?? 0),
                        0,
                      );
                    return (
                      <tr key={item.run_id} className="transition-colors hover:bg-raised/60">
                        <td className="px-4 py-3 font-mono text-xs font-semibold text-bone">
                          {item.module}
                        </td>
                        <td
                          className="whitespace-nowrap px-4 py-3 font-mono text-xs text-sand"
                          title={item.run_id}
                        >
                          {item.run_id.slice(0, 8)}
                        </td>
                        <td className="whitespace-nowrap px-4 py-3 text-xs text-sand">
                          {new Date(item.created_at).toLocaleString()}
                        </td>
                        <td className="px-4 py-3">
                          <span
                            className={`border px-2 py-0.5 text-xs font-medium ${runStatusBadge(item.status)}`}
                          >
                            {item.status}
                          </span>
                        </td>
                        <td className="whitespace-nowrap px-4 py-3 text-xs text-sand">
                          {plural(item.rules?.length ?? 0, 'rule')},{' '}
                          {plural(parityCount, 'comparison')},{' '}
                          {plural(item.changes?.length ?? 0, 'change')}
                        </td>
                        <td className="px-4 py-3 text-right">
                          <button
                            type="button"
                            onClick={() => onInspectRun(item)}
                            className="inline-flex items-center gap-1.5 whitespace-nowrap border border-bone/25 px-2.5 py-1.5 text-xs font-medium text-bone transition-colors hover:border-phosphor/60 hover:text-phosphor"
                          >
                            View evidence
                            <ArrowRight aria-hidden="true" className="h-3 w-3" />
                          </button>
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          )}
        </section>
      </div>

      <footer className="border-t border-bone/10 bg-void/90">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-3 px-4 py-4 text-xs text-ash sm:px-6">
          <p>
            Team {PROJECT_INFO.team.name}, {PROJECT_INFO.challenge}
          </p>
          <ApiEndpointBadge />
        </div>
      </footer>
    </div>
  );
}

export default OverviewView;
