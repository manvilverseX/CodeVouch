'use client';

import { useState, type MouseEvent } from 'react';
import {
  Activity,
  ArrowRight,
  Clock,
  RefreshCw,
} from 'lucide-react';
import ApiEndpointBadge from '@/components/ApiEndpointBadge';
import ScrollReveal from '@/components/ScrollReveal';
import SpotlightCard from '@/components/SpotlightCard';
import type { WorkspaceView } from '@/components/TopNavHeader';
import { EmptyState, InvalidInputState, LoadingState } from '@/components/WorkspaceStates';
import { BUNDLED_COBOL_SAMPLES, type SampleModuleId } from '@/data/mock-samples';
import type { RunResponse } from '@/lib/api-types';

export interface OverviewViewProps {
  selectedModule: SampleModuleId;
  runs: RunResponse[];
  isLoadingRuns: boolean;
  isExecuting: boolean;
  scrollY?: number;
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
      'Copybook ERRCODES.cpy & Luhn checksum validation',
    ],
  },
  INTCALC: {
    badge: 'Hero Benchmark · Financial Math',
    bullets: [
      'COMP-3 packed decimals & ACT/360 · ACT/365 math',
      'Catch comment-vs-code rounding discrepancy',
    ],
  },
};

function runStatusBadge(status: RunResponse['status']): string {
  switch (status) {
    case 'completed':
      return 'border-emerald-400/30 bg-[#0F3D3A] text-emerald-100';
    case 'failed':
      return 'border-rose-300/35 bg-[#560F16] text-rose-200';
    case 'running':
      return 'border-sky-300/35 bg-sky-950/60 text-sky-200';
    case 'pending':
    default:
      return 'border-amber-300/35 bg-amber-950/60 text-amber-200';
  }
}

/**
 * View 1 — Editorial financial-engineering landing page featuring staggered
 * `heroReveal` entry, `creamShimmer` primary CTA sheen, parallax geometric grid
 * with cursor radial flashlight, 3D-tilting `SpotlightCard`s, and 180ms-staggered `ScrollReveal`.
 */
export function OverviewView({
  selectedModule,
  runs,
  isLoadingRuns,
  isExecuting,
  scrollY = 0,
  runsError,
  onStartNewVerification,
  onStartModuleVerification,
  onOpenModuleWorkspace,
  onInspectRun,
  onRefreshRuns,
  onDismissRunsError,
  onNavigate,
}: OverviewViewProps) {
  const [heroCursor, setHeroCursor] = useState<{ x: number; y: number }>({ x: 0, y: 0 });
  const [heroHovered, setHeroHovered] = useState(false);

  const handleHeroMouseMove = (event: MouseEvent<HTMLElement>) => {
    const rect = event.currentTarget.getBoundingClientRect();
    setHeroCursor({
      x: event.clientX - rect.left,
      y: event.clientY - rect.top,
    });
  };

  const gridParallaxY = (scrollY * 0.15).toFixed(2);

  return (
    <div className="flex flex-col">
      {/* Framed Bordo Hero Surface with scroll parallax & cursor-following radial flashlight */}
      <section
        onMouseMove={handleHeroMouseMove}
        onMouseEnter={() => setHeroHovered(true)}
        onMouseLeave={() => setHeroHovered(false)}
        className="relative overflow-hidden border-b border-[#F5DABF]/15 bg-[#6C151E]/80"
      >
        {/* Base geometric grid with scroll parallax */}
        <div
          aria-hidden="true"
          className="pointer-events-none absolute -inset-y-16 inset-x-0 cv-hero-grid opacity-65"
          style={{
            transform: `translate3d(0, ${gridParallaxY}px, 0)`,
            maskImage:
              'radial-gradient(ellipse 85% 75% at 50% 45%, rgba(0,0,0,1) 25%, rgba(0,0,0,0) 100%)',
            WebkitMaskImage:
              'radial-gradient(ellipse 85% 75% at 50% 45%, rgba(0,0,0,1) 25%, rgba(0,0,0,0) 100%)',
          }}
        />

        {/* Cursor-illuminated architectural grid overlay */}
        <div
          aria-hidden="true"
          className="pointer-events-none absolute -inset-y-16 inset-x-0 cv-hero-grid-lit transition-opacity duration-300"
          style={{
            opacity: heroHovered ? 1 : 0,
            transform: `translate3d(0, ${gridParallaxY}px, 0)`,
            maskImage: `radial-gradient(280px circle at ${heroCursor.x}px ${heroCursor.y}px, rgba(0,0,0,1) 0%, rgba(0,0,0,0) 100%)`,
            WebkitMaskImage: `radial-gradient(280px circle at ${heroCursor.x}px ${heroCursor.y}px, rgba(0,0,0,1) 0%, rgba(0,0,0,0) 100%)`,
          }}
        />

        {/* Cursor radial warm Cream glow (rgba(245, 218, 191, 0.12)) */}
        <div
          aria-hidden="true"
          className="pointer-events-none absolute inset-0 transition-opacity duration-300"
          style={{
            opacity: heroHovered ? 1 : 0,
            background: `radial-gradient(380px circle at ${heroCursor.x}px ${heroCursor.y}px, rgba(245, 218, 191, 0.12), transparent 65%)`,
          }}
        />

        <div className="relative mx-auto flex max-w-4xl flex-col items-center px-4 py-16 text-center sm:px-6 sm:py-20">
          <span
            style={{ animationDelay: '0ms' }}
            className="cv-hero-reveal inline-flex items-center rounded-full bg-[#F5DABF] px-3.5 py-1 text-[10px] font-semibold uppercase tracking-[0.14em] text-[#4A0D14] shadow-sm"
          >
            Verified AI Modernization · Track 1 PS-01
          </span>

          <h1
            style={{ animationDelay: '90ms' }}
            className="cv-hero-reveal mt-6 font-serif text-4xl font-semibold leading-[1.1] tracking-tight text-[#F5DABF] sm:text-5xl lg:text-[54px]"
          >
            Modernize with confidence.
            <br />
            Verify every change.
          </h1>

          <p
            style={{ animationDelay: '180ms' }}
            className="cv-hero-reveal mt-5 max-w-2xl text-sm leading-relaxed text-[#F5DABF]/80 sm:text-base"
          >
            CodeVouch extracts business rules, tests Java behaviour against legacy execution, and
            prepares verifiable evidence with cryptographic audit traceability.
          </p>

          <div
            style={{ animationDelay: '270ms' }}
            className="cv-hero-reveal mt-8 flex flex-wrap items-center justify-center gap-3.5"
          >
            <button
              type="button"
              onClick={onStartNewVerification}
              className="group relative inline-flex items-center gap-2 overflow-hidden rounded-lg bg-[#F5DABF] px-5 py-2.5 text-sm font-semibold text-[#4A0D14] shadow-sm transition-all duration-200 hover:scale-[1.02] hover:shadow-[0_0_25px_rgba(245,218,191,0.3)] active:scale-[0.98]"
            >
              {/* Periodic 4s shimmer sweep */}
              <span
                aria-hidden="true"
                className="cv-cream-shimmer pointer-events-none absolute inset-y-0 left-0 w-1/2 bg-gradient-to-r from-transparent via-white/60 to-transparent"
              />
              {/* Immediate hover sheen */}
              <span
                aria-hidden="true"
                className="pointer-events-none absolute inset-y-0 left-0 w-1/2 -translate-x-[160%] skew-x-[-18deg] bg-gradient-to-r from-transparent via-white/75 to-transparent transition-transform duration-700 group-hover:translate-x-[260%]"
              />
              <span className="relative z-10">Start New Verification</span>
              <ArrowRight className="relative z-10 h-4 w-4 transition-transform duration-200 group-hover:translate-x-1" />
            </button>

            <button
              type="button"
              onClick={() => onNavigate('analytics')}
              className="inline-flex items-center gap-2 rounded-lg border border-[#F5DABF]/40 bg-[#560F16]/70 px-5 py-2.5 text-sm font-medium text-[#F5DABF] transition-all duration-200 hover:border-[#F5DABF]/75 hover:bg-[#560F16]"
            >
              View Benchmark Results
            </button>
          </div>
        </div>
      </section>

      {/* Module Selection Section with bold ScrollReveal (180ms stagger) & 3D SpotlightCards */}
      <section aria-label="Pinned COBOL Sample Modules" className="bg-transparent px-4 py-14 sm:px-6">
        <div className="mx-auto max-w-4xl">
          <ScrollReveal className="text-center">
            <h2 className="font-serif text-2xl font-semibold tracking-tight text-[#F5DABF] sm:text-3xl">
              Choose a COBOL Module to Verify
            </h2>
            <p className="mt-1.5 text-sm text-[#F5DABF]/75">
              Select a bundled module to analyze, test, and translate.
            </p>
          </ScrollReveal>

          <div className="mt-8 grid grid-cols-1 gap-6 md:grid-cols-2">
            {MODULE_ORDER.map((moduleId, idx) => {
              const sample = BUNDLED_COBOL_SAMPLES[moduleId];
              const meta = MODULE_DETAILS[moduleId];
              const isSelected = selectedModule === moduleId;
              const linesCount = sample.source.split(/\r?\n/).length;

              return (
                <ScrollReveal
                  key={moduleId}
                  direction={idx === 0 ? 'left' : 'right'}
                  delayMs={120 + idx * 120}
                >
                  <SpotlightCard
                    className={`h-full border bg-[#F5DABF] text-[#4A0D14] shadow-lg shadow-black/25 ${
                      isSelected ? 'border-[#FFF5EB] ring-2 ring-[#F5DABF]/40' : 'border-[#F5DABF]/60'
                    }`}
                  >
                    <article className="flex h-full flex-col justify-between gap-6 p-7">
                      <div className="space-y-4">
                        <div className="flex flex-wrap items-center justify-between gap-2">
                          <h3 className="font-mono text-lg font-bold text-[#4A0D14]">
                            {sample.filename}
                          </h3>

                          <div className="flex flex-wrap items-center gap-1.5">
                            <span className="rounded-full border border-[#560F16]/25 bg-[#560F16]/10 px-2.5 py-0.5 text-[11px] font-semibold text-[#560F16]">
                              {meta.badge}
                            </span>
                            <span className="rounded-full border border-[#560F16]/25 bg-[#560F16]/10 px-2.5 py-0.5 font-mono text-[11px] font-semibold text-[#560F16]">
                              {linesCount} lines
                            </span>
                          </div>
                        </div>

                        <ul className="space-y-2 text-xs font-medium leading-relaxed text-[#560F16]">
                          {meta.bullets.map((bullet) => (
                            <li key={bullet} className="flex items-start gap-2">
                              <span className="text-[#4A0D14]">•</span>
                              <span>{bullet}</span>
                            </li>
                          ))}
                        </ul>
                      </div>

                      <div className="space-y-2.5 pt-1">
                        <button
                          type="button"
                          disabled={isExecuting}
                          onClick={() => onStartModuleVerification(moduleId)}
                          className="group/btn inline-flex w-full items-center justify-center gap-2 rounded-xl bg-[#560F16] px-4 py-3 text-xs font-semibold text-[#F5DABF] shadow-sm transition-all duration-200 hover:bg-[#4A0D14] active:scale-[0.99] disabled:cursor-not-allowed disabled:opacity-50"
                        >
                          <span>Verify {moduleId}</span>
                          <ArrowRight className="h-3.5 w-3.5 -translate-x-2 opacity-0 transition-all duration-200 group-hover/btn:translate-x-0 group-hover/btn:opacity-100" />
                        </button>

                        <div className="flex items-center justify-between font-mono text-[11px] text-[#560F16]/85">
                          <span>Copybooks: {sample.copybooks.join(', ')}</span>
                          <button
                            type="button"
                            disabled={isExecuting}
                            onClick={() => onOpenModuleWorkspace(moduleId)}
                            className="font-semibold underline decoration-[#560F16]/40 underline-offset-2 transition-colors duration-200 hover:text-[#4A0D14]"
                          >
                            Inspect source
                          </button>
                        </div>
                      </div>
                    </article>
                  </SpotlightCard>
                </ScrollReveal>
              );
            })}
          </div>
        </div>
      </section>

      {/* Live Recent Activity Section */}
      <ScrollReveal delayMs={120}>
        <section
          aria-label="Recent Verification Activity"
          className="border-t border-[#F5DABF]/15 bg-transparent px-4 py-10 sm:px-6"
        >
          <div className="mx-auto max-w-6xl space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div>
                <h2 className="text-base font-semibold text-[#F5DABF]">Recent Activity</h2>
                <p className="text-xs text-[#F5DABF]/70">
                  Live backend verification runs from <code className="font-mono">GET /api/runs</code>.
                </p>
              </div>

              <button
                type="button"
                disabled={isLoadingRuns}
                onClick={onRefreshRuns}
                className="inline-flex items-center gap-1.5 rounded-lg border border-[#F5DABF]/25 bg-[#560F16] px-3 py-1.5 text-xs font-medium text-[#F5DABF] transition-all duration-200 hover:bg-[#6C151E] disabled:opacity-50"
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
                    className="group inline-flex items-center gap-1.5 rounded-lg bg-[#F5DABF] px-3.5 py-2 text-xs font-semibold text-[#4A0D14] transition-all duration-200 hover:scale-[1.02] hover:shadow-[0_0_25px_rgba(245,218,191,0.3)] active:scale-[0.98]"
                  >
                    <span>Open Verification Workspace</span>
                    <ArrowRight className="h-3.5 w-3.5 transition-transform duration-200 group-hover:translate-x-1" />
                  </button>
                }
              />
            ) : (
              <div className="overflow-hidden rounded-xl border border-[#F5DABF]/20 bg-[#560F16]/90">
                <div className="overflow-x-auto">
                  <table className="w-full text-left text-sm">
                    <thead className="border-b border-[#F5DABF]/15 bg-[#3E0A10] text-[11px] font-medium uppercase tracking-wider text-[#F5DABF]/70">
                      <tr>
                        <th className="px-4 py-3">Module</th>
                        <th className="px-4 py-3">Run ID</th>
                        <th className="px-4 py-3">Baseline</th>
                        <th className="px-4 py-3">Status</th>
                        <th className="px-4 py-3">Evidence</th>
                        <th className="px-4 py-3 text-right">Action</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-[#F5DABF]/10 text-[#F5DABF]/90">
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
                          <tr key={item.run_id} className="transition hover:bg-[#6C151E]/60">
                            <td className="px-4 py-3 font-mono text-xs font-semibold text-[#F5DABF]">
                              {item.module}
                            </td>
                            <td className="px-4 py-3 font-mono text-xs text-[#F5DABF]/70">
                              {item.run_id}
                            </td>
                            <td className="px-4 py-3">
                              <span className="rounded border border-[#F5DABF]/25 bg-[#4A0D14] px-2 py-0.5 font-mono text-xs text-[#F5DABF]">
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
                            <td className="px-4 py-3 text-xs text-[#F5DABF]/80">
                              {rulesCount} rules · {parityCount} parity · {changesCount} changes
                            </td>
                            <td className="px-4 py-3 text-right">
                              <button
                                type="button"
                                onClick={() => onInspectRun(item)}
                                className="inline-flex items-center gap-1 rounded-lg border border-[#F5DABF]/25 bg-[#4A0D14] px-2.5 py-1.5 text-xs font-medium text-[#F5DABF] transition-all duration-200 hover:bg-[#6C151E]"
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
      </ScrollReveal>

      {/* Minimal Bottom Footer Strip */}
      <footer className="border-t border-[#F5DABF]/15 bg-[#410B11]/85 px-4 py-3.5 sm:px-6">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-2 text-[11px] text-[#F5DABF]/70">
          <p>
            GnuCOBOL Sandbox: Ready · Java Runtime: Ready · Audit Trail: Enforced (C1–C16 Contracts)
          </p>
          <ApiEndpointBadge />
        </div>
      </footer>
    </div>
  );
}

export default OverviewView;
