'use client';

import { useMemo, useState } from 'react';
import {
  AlertCircle,
  AlertTriangle,
  ArrowLeft,
  BookOpenCheck,
  CheckCircle2,
  ClipboardCheck,
  Clock,
  Code2,
  GitCompareArrows,
  LocateFixed,
  Play,
  ShieldCheck,
  X,
} from 'lucide-react';
import CodeEditor from '@/components/CodeEditor';
import type { SourceJumpTarget } from '@/components/RiskCard';
import {
  AuditTrailSection,
  Stage1RulesPanel,
  Stage2ParityPanel,
  Stage3TranslationPanel,
  summarizeParityResults,
  type PerChangeReviewUiState,
} from '@/components/StagePanels';
import type { WorkspaceView } from '@/components/TopNavHeader';
import { EmptyState } from '@/components/WorkspaceStates';
import { resolveBundledSource, type SampleModuleId } from '@/data/mock-samples';
import type {
  AuditTrailResponse,
  ChangeReviewRequest,
  ChangeUnit,
  ExtractedRule,
  ParityResult,
  RunResponse,
} from '@/lib/api-types';

export type EvidenceSectionTab = 'comparison' | 'rules' | 'review' | 'audit';

export interface ResultsEvidenceViewProps {
  selectedModule: SampleModuleId;
  run: RunResponse | null;
  rules: ExtractedRule[];
  changes: ChangeUnit[];
  parityResults: ParityResult[];
  audit: AuditTrailResponse | null;
  auditPending: boolean;
  compareLegacyEnabled: boolean;
  reviewStates: Record<string, PerChangeReviewUiState>;
  isRefreshing: boolean;
  isExecuting: boolean;
  activeEvidenceTab: EvidenceSectionTab;
  highlightedTarget: SourceJumpTarget | null;
  activeSourceFile: string;
  sourceJumpNotice: string | null;
  onChangeEvidenceTab: (tab: EvidenceSectionTab) => void;
  onNavigate: (view: WorkspaceView) => void;
  onJumpToSource: (target: SourceJumpTarget) => void;
  onOpenInFullExplorer: (target: SourceJumpTarget) => void;
  onClearHighlight: () => void;
  onRefreshChanges: () => void;
  onRefreshAudit: () => void;
  onSubmitReview: (changeId: string, payload: ChangeReviewRequest) => Promise<boolean>;
}

interface ResultVerdictBanner {
  label:
    | 'Outputs Match'
    | 'Differences Detected'
    | 'Verification Incomplete'
    | 'Execution Failed'
    | 'Comparison Unavailable';
  description: string;
  toneClasses: string;
  badgeClasses: string;
  icon: typeof CheckCircle2;
}

function deriveResultVerdict(
  run: RunResponse,
  parityResults: ParityResult[],
  compareLegacyEnabled: boolean,
): ResultVerdictBanner {
  if (run.status === 'failed') {
    return {
      label: 'Execution Failed',
      description:
        'The backend run ended with status "failed". Review error diagnostics, repair attempts, and parity logs below.',
      toneClasses: 'border-rose-200 bg-rose-50 text-rose-950',
      badgeClasses: 'border-rose-200 bg-white text-rose-700',
      icon: AlertTriangle,
    };
  }

  const summary = summarizeParityResults(run, parityResults, compareLegacyEnabled);

  if (summary.status === 'error') {
    return {
      label: 'Execution Failed',
      description: `${summary.errorCount} parity check(s) returned legacy_error or candidate_error. Inspect failing fields and source lines below.`,
      toneClasses: 'border-rose-200 bg-rose-50 text-rose-950',
      badgeClasses: 'border-rose-200 bg-white text-rose-700',
      icon: AlertTriangle,
    };
  }

  if (summary.status === 'mismatch') {
    return {
      label: 'Differences Detected',
      description: `Observed behavioural differences in ${summary.mismatchCount} of ${parityResults.length} comparison record(s). Click any legacy_source link to inspect the COBOL line.`,
      toneClasses: 'border-amber-200 bg-amber-50 text-amber-950',
      badgeClasses: 'border-amber-200 bg-white text-amber-800',
      icon: AlertTriangle,
    };
  }

  if (summary.status === 'match_confirmed') {
    return {
      label: 'Outputs Match',
      description: `Observed parity on ${summary.matchCount} of ${parityResults.length} backend fixture comparison(s) with compare_legacy enabled and 0 field differences.`,
      toneClasses: 'border-emerald-200 bg-emerald-50 text-emerald-950',
      badgeClasses: 'border-emerald-200 bg-white text-emerald-700',
      icon: CheckCircle2,
    };
  }

  if (summary.status === 'match_unconfirmed' || summary.status === 'skipped') {
    return {
      label: 'Comparison Unavailable',
      description:
        summary.status === 'match_unconfirmed'
          ? `Java compiled and executed (${summary.matchCount}/${parityResults.length}), but compare_legacy=false was used — COBOL vs. Java parity is unconfirmed.`
          : `Legacy comparison was skipped (${summary.skippedCount} of ${parityResults.length}). Enable compare_legacy=true and re-run to compare COBOL and Java outputs.`,
      toneClasses: 'border-blue-200 bg-blue-50 text-blue-950',
      badgeClasses: 'border-blue-200 bg-white text-blue-800',
      icon: AlertCircle,
    };
  }

  if (run.status === 'pending' || run.status === 'running') {
    return {
      label: 'Verification Incomplete',
      description: `Run status is "${run.status}". Complete stage execution to obtain full behavioural evidence.`,
      toneClasses: 'border-amber-200 bg-amber-50 text-amber-950',
      badgeClasses: 'border-amber-200 bg-white text-amber-800',
      icon: Clock,
    };
  }

  return {
    label: 'Comparison Unavailable',
    description:
      'No ParityResult records were returned for this run. COBOL vs. Java comparison cannot be declared without backend comparison evidence.',
    toneClasses: 'border-slate-200 bg-slate-100 text-slate-900',
    badgeClasses: 'border-slate-300 bg-white text-slate-700',
    icon: Clock,
  };
}

/**
 * View 3 — Results & Evidence screen presenting a judge-friendly verdict banner,
 * field-level COBOL vs Java comparisons, extracted rules, Per-Change Risk Cards,
 * human Accept/Edit/Reject review, clickable inline source jump preview, and audit log.
 */
export function ResultsEvidenceView({
  selectedModule,
  run,
  rules,
  changes,
  parityResults,
  audit,
  auditPending,
  compareLegacyEnabled,
  reviewStates,
  isRefreshing,
  isExecuting,
  activeEvidenceTab,
  highlightedTarget,
  activeSourceFile,
  sourceJumpNotice,
  onChangeEvidenceTab,
  onNavigate,
  onJumpToSource,
  onOpenInFullExplorer,
  onClearHighlight,
  onRefreshChanges,
  onRefreshAudit,
  onSubmitReview,
}: ResultsEvidenceViewProps) {
  const [inlinePreviewOpen, setInlinePreviewOpen] = useState(false);

  const handleLocalJumpToSource = (target: SourceJumpTarget) => {
    onJumpToSource(target);
    setInlinePreviewOpen(true);
  };

  const resolvedPreviewSource = useMemo(() => {
    if (!highlightedTarget) {
      return resolveBundledSource(activeSourceFile);
    }
    return resolveBundledSource(highlightedTarget.file) ?? resolveBundledSource(activeSourceFile);
  }, [highlightedTarget, activeSourceFile]);

  const totalTokens = useMemo(
    () => (run?.token_ledger ?? []).reduce((sum, item) => sum + item.total_tokens, 0),
    [run?.token_ledger],
  );

  if (!run) {
    return (
      <div className="flex flex-col gap-6">
        <section className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
          <div>
            <button
              type="button"
              onClick={() => onNavigate('workspace')}
              className="inline-flex items-center gap-1 text-xs font-medium text-slate-500 transition hover:text-slate-900"
            >
              <ArrowLeft className="h-3.5 w-3.5" />
              Back to Verification Workspace
            </button>
            <h1 className="mt-1 text-xl font-semibold tracking-tight text-slate-900">
              Results &amp; Evidence
            </h1>
          </div>
        </section>

        <EmptyState
          title="No verification run selected yet"
          description={`Run ${selectedModule} in the Verification Workspace (or select a recent run from Overview) to review parity verdicts, diffs, Risk Cards, human approvals, and the SHA-256 audit chain.`}
          action={
            <button
              type="button"
              onClick={() => onNavigate('workspace')}
              className="inline-flex items-center gap-1.5 rounded-lg bg-blue-600 px-4 py-2 text-xs font-medium text-white shadow-sm transition hover:bg-blue-700"
            >
              <Play className="h-3.5 w-3.5" />
              Go to Verification Workspace
            </button>
          }
        />
      </div>
    );
  }

  const verdict = deriveResultVerdict(run, parityResults, compareLegacyEnabled);
  const VerdictIcon = verdict.icon;

  const subTabs: Array<{
    id: EvidenceSectionTab;
    label: string;
    countLabel: string;
    icon: typeof GitCompareArrows;
  }> = [
    {
      id: 'comparison',
      label: 'Comparison Results',
      countLabel: `${parityResults.length}`,
      icon: GitCompareArrows,
    },
    {
      id: 'rules',
      label: 'Extracted Rules',
      countLabel: `${rules.length}`,
      icon: BookOpenCheck,
    },
    {
      id: 'review',
      label: 'Changes & Human Review',
      countLabel: `${changes.length}`,
      icon: ClipboardCheck,
    },
    {
      id: 'audit',
      label: 'Audit Log',
      countLabel: audit ? `${audit.event_count}` : '—',
      icon: ShieldCheck,
    },
  ];

  return (
    <div className="flex flex-col gap-6">
      {/* Header + Navigation Breadcrumbs */}
      <section className="flex flex-col gap-4 rounded-2xl border border-slate-200 bg-white p-5 shadow-sm sm:flex-row sm:items-center sm:justify-between">
        <div className="space-y-1.5">
          <div className="flex flex-wrap items-center gap-3 text-xs font-medium text-slate-500">
            <button
              type="button"
              onClick={() => onNavigate('overview')}
              className="inline-flex items-center gap-1 transition hover:text-slate-900"
            >
              <ArrowLeft className="h-3.5 w-3.5" />
              Overview
            </button>
            <span>/</span>
            <button
              type="button"
              onClick={() => onNavigate('workspace')}
              className="transition hover:text-slate-900"
            >
              Verification Workspace
            </button>
            <span>/</span>
            <span className="text-slate-900">Results &amp; Evidence</span>
          </div>

          <div className="flex flex-wrap items-center gap-2.5">
            <h1 className="text-xl font-semibold tracking-tight text-slate-900">
              Results &amp; Evidence
            </h1>
            <span className="rounded-full border border-blue-200 bg-blue-50 px-2.5 py-0.5 font-mono text-xs font-semibold text-blue-800">
              {run.module}
            </span>
            <span className="rounded-full border border-slate-200 bg-slate-50 px-2.5 py-0.5 font-mono text-xs text-slate-700">
              {run.baseline}
            </span>
            <span className="font-mono text-xs text-slate-500">run_id: {run.run_id}</span>
          </div>
        </div>

        <button
          type="button"
          onClick={() => onNavigate('workspace')}
          className="inline-flex w-fit items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3.5 py-2 text-xs font-medium text-slate-700 shadow-sm transition hover:bg-slate-50"
        >
          <Code2 className="h-3.5 w-3.5 text-slate-500" />
          Open Source Explorer
        </button>
      </section>

      {/* A. Clear Judge-Ready Result Summary Banner */}
      <section
        aria-label="Verification Verdict Summary"
        className={`flex flex-col gap-4 rounded-2xl border p-5 shadow-sm ${verdict.toneClasses}`}
      >
        <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
          <div className="flex items-start gap-3">
            <div className="mt-0.5 flex h-10 w-10 shrink-0 items-center justify-center rounded-xl border border-current/15 bg-white/80">
              <VerdictIcon className="h-5 w-5" />
            </div>
            <div className="space-y-1">
              <div className="flex flex-wrap items-center gap-2">
                <h2 className="text-lg font-semibold">{verdict.label}</h2>
                <span
                  className={`rounded-full border px-2.5 py-0.5 font-mono text-[11px] font-medium ${verdict.badgeClasses}`}
                >
                  run status: {run.status}
                </span>
              </div>
              <p className="max-w-3xl text-sm leading-relaxed opacity-90">{verdict.description}</p>
            </div>
          </div>

          <div className="grid grid-cols-2 gap-2 sm:grid-cols-4 sm:gap-2.5">
            <div className="rounded-xl border border-black/10 bg-white/80 px-3 py-2">
              <div className="font-mono text-[10px] uppercase text-slate-500">Rules</div>
              <div className="font-mono text-sm font-semibold text-slate-900">{rules.length}</div>
            </div>
            <div className="rounded-xl border border-black/10 bg-white/80 px-3 py-2">
              <div className="font-mono text-[10px] uppercase text-slate-500">Parity</div>
              <div className="font-mono text-sm font-semibold text-slate-900">
                {parityResults.length}
              </div>
            </div>
            <div className="rounded-xl border border-black/10 bg-white/80 px-3 py-2">
              <div className="font-mono text-[10px] uppercase text-slate-500">Changes</div>
              <div className="font-mono text-sm font-semibold text-slate-900">
                {changes.length}
              </div>
            </div>
            <div className="rounded-xl border border-black/10 bg-white/80 px-3 py-2">
              <div className="font-mono text-[10px] uppercase text-slate-500">Tokens</div>
              <div className="font-mono text-sm font-semibold text-slate-900">
                {totalTokens > 0 ? totalTokens.toLocaleString() : 'N/A'}
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* Inline Clickable Source Reference Preview when jumping from Risk Cards / Rules / Diffs */}
      {(inlinePreviewOpen || sourceJumpNotice) && resolvedPreviewSource && (
        <section
          aria-label="Inline Highlighted COBOL Source Reference"
          className="flex flex-col gap-3 rounded-2xl border border-blue-200 bg-white p-4 shadow-sm"
        >
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex flex-wrap items-center gap-2">
              <LocateFixed className="h-4 w-4 text-blue-600" />
              <span className="text-xs font-semibold uppercase tracking-wider text-slate-700">
                Source Reference Inspector
              </span>
              <span className="font-mono text-xs font-semibold text-slate-900">
                {resolvedPreviewSource.filename}
              </span>
              {highlightedTarget && (
                <span className="rounded-full border border-blue-200 bg-blue-50 px-2.5 py-0.5 font-mono text-[11px] font-medium text-blue-800">
                  Lines {highlightedTarget.start}
                  {highlightedTarget.end && highlightedTarget.end !== highlightedTarget.start
                    ? `–${highlightedTarget.end}`
                    : ''}
                  {highlightedTarget.label ? ` · ${highlightedTarget.label}` : ''}
                </span>
              )}
            </div>

            <div className="flex flex-wrap items-center gap-2">
              {highlightedTarget && (
                <button
                  type="button"
                  onClick={() => onOpenInFullExplorer(highlightedTarget)}
                  className="rounded-lg border border-blue-200 bg-blue-50 px-2.5 py-1 text-xs font-medium text-blue-800 transition hover:bg-blue-100"
                >
                  Open in Full Source Explorer
                </button>
              )}
              <button
                type="button"
                onClick={() => {
                  setInlinePreviewOpen(false);
                  onClearHighlight();
                }}
                aria-label="Close source reference preview"
                className="inline-flex items-center gap-1 rounded-lg border border-slate-200 bg-white px-2.5 py-1 text-xs font-medium text-slate-700 hover:bg-slate-50"
              >
                <X className="h-3.5 w-3.5" />
                Close
              </button>
            </div>
          </div>

          {sourceJumpNotice && (
            <p className="rounded-lg border border-amber-200 bg-amber-50 px-3 py-2 text-xs text-amber-800">
              {sourceJumpNotice}
            </p>
          )}

          <CodeEditor
            value={resolvedPreviewSource.source}
            language="plaintext"
            theme="vs-dark"
            height="280px"
            readOnly
            highlightedRange={
              highlightedTarget &&
              highlightedTarget.file.toUpperCase() ===
                resolvedPreviewSource.filename.toUpperCase()
                ? {
                    startLine: highlightedTarget.start,
                    endLine: highlightedTarget.end,
                  }
                : null
            }
            highlightTone={highlightedTarget?.tone ?? 'info'}
          />
        </section>
      )}

      {/* C. Organized Evidence Chain Tabs */}
      <div
        role="tablist"
        aria-label="Evidence Sections"
        className="flex flex-wrap items-center gap-2 border-b border-slate-200 pb-3"
      >
        {subTabs.map((tab) => {
          const Icon = tab.icon;
          const isActive = activeEvidenceTab === tab.id;
          return (
            <button
              key={tab.id}
              type="button"
              role="tab"
              aria-selected={isActive}
              onClick={() => onChangeEvidenceTab(tab.id)}
              className={`inline-flex items-center gap-2 rounded-lg border px-3.5 py-2 text-xs font-medium transition ${
                isActive
                  ? 'border-slate-900 bg-slate-900 text-white shadow-sm'
                  : 'border-slate-200 bg-white text-slate-700 hover:bg-slate-50'
              }`}
            >
              <Icon className={`h-3.5 w-3.5 ${isActive ? 'text-teal-300' : 'text-slate-400'}`} />
              <span>{tab.label}</span>
              <span
                className={`rounded-full px-1.5 py-0.5 font-mono text-[10px] ${
                  isActive ? 'bg-slate-800 text-slate-200' : 'bg-slate-100 text-slate-600'
                }`}
              >
                {tab.countLabel}
              </span>
            </button>
          );
        })}
      </div>

      {/* B–F. Focused tab content */}
      {activeEvidenceTab === 'comparison' && (
        <Stage2ParityPanel
          run={run}
          parityResults={parityResults}
          compareLegacyEnabled={compareLegacyEnabled}
          onJumpToSource={handleLocalJumpToSource}
        />
      )}

      {activeEvidenceTab === 'rules' && (
        <Stage1RulesPanel
          run={run}
          rules={rules}
          audit={audit}
          onJumpToSource={handleLocalJumpToSource}
        />
      )}

      {activeEvidenceTab === 'review' && (
        <Stage3TranslationPanel
          run={run}
          rules={rules}
          changes={changes}
          audit={audit}
          auditPending={auditPending}
          compareLegacyEnabled={compareLegacyEnabled}
          reviewStates={reviewStates}
          isRefreshing={isRefreshing}
          isExecuting={isExecuting}
          showAuditSection={false}
          onJumpToSource={handleLocalJumpToSource}
          onRefreshChanges={onRefreshChanges}
          onRefreshAudit={onRefreshAudit}
          onSubmitReview={onSubmitReview}
        />
      )}

      {activeEvidenceTab === 'audit' && (
        <AuditTrailSection
          audit={audit}
          auditPending={auditPending}
          isExecuting={isExecuting}
          onRefreshAudit={onRefreshAudit}
        />
      )}
    </div>
  );
}

export default ResultsEvidenceView;
