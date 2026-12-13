'use client';

import { useEffect, useMemo, useState, type RefObject } from 'react';
import {
  ArrowLeft,
  ArrowRight,
  ChevronDown,
  ChevronUp,
  Code2,
  Layers,
  LocateFixed,
  Play,
  RotateCcw,
  SlidersHorizontal,
} from 'lucide-react';
import CodeEditor from '@/components/CodeEditor';
import FaultRecoveryPanel from '@/components/FaultRecoveryPanel';
import type { SourceJumpTarget } from '@/components/RiskCard';
import SampleSelector from '@/components/SampleSelector';
import ScrollReveal from '@/components/ScrollReveal';
import StageStepper from '@/components/StageStepper';
import {
  AuditTrailSection,
  Stage1RulesPanel,
  Stage2ParityPanel,
  Stage3TranslationPanel,
  type PerChangeReviewUiState,
} from '@/components/StagePanels';
import type { WorkspaceView } from '@/components/TopNavHeader';
import {
  InvalidInputState,
  LoadingState,
  ReadyState,
} from '@/components/WorkspaceStates';
import {
  BUNDLED_COBOL_SAMPLES,
  EVIDENCE_STAGES,
  resolveBundledSource,
  type SampleModuleId,
} from '@/data/mock-samples';
import type {
  AuditTrailResponse,
  ChangeReviewRequest,
  ChangeUnit,
  ExtractedRule,
  FaultMode,
  ParityResult,
  RunResponse,
} from '@/lib/api-types';

export interface WorkspaceErrorPayload {
  source: 'run' | 'changes' | 'review' | 'audit' | 'probe';
  status?: number;
  code: string;
  message: string;
  retryable: boolean;
  attempt: number;
  rawDetail?: unknown;
}

export interface VerificationWorkspaceViewProps {
  selectedModule: SampleModuleId;
  selectedBaseline: RunResponse['baseline'];
  enableRepair: boolean;
  compareLegacy: boolean;
  selectedFaultMode: FaultMode | null;
  currentStage: number;
  run: RunResponse | null;
  rules: ExtractedRule[];
  changes: ChangeUnit[];
  parityResults: ParityResult[];
  audit: AuditTrailResponse | null;
  auditPending: boolean;
  reviewStates: Record<string, PerChangeReviewUiState>;
  isExecuting: boolean;
  isRefreshing: boolean;
  isProbing: boolean;
  executionPhaseLabel: string;
  probeResult: unknown;
  errorState: WorkspaceErrorPayload | null;
  retryAction?: { label: string; handler: () => void };
  retryableBannerPayload: {
    status?: number;
    code: string;
    message: string;
    attempt: number;
    retryLabel: string;
  } | null;
  completedStages: number[];
  pendingStages: number[];
  errorStages: number[];
  stageStatusLabels: Record<number, string>;
  activeSourceFile: string;
  highlightedTarget: SourceJumpTarget | null;
  sourceJumpNotice: string | null;
  sourceViewerRef: RefObject<HTMLElement>;
  onNavigate: (view: WorkspaceView) => void;
  onSelectModule: (moduleId: SampleModuleId) => void;
  onSelectBaseline: (baseline: RunResponse['baseline']) => void;
  onToggleCompareLegacy: (next: boolean) => void;
  onToggleEnableRepair: (next: boolean) => void;
  onSelectFaultMode: (mode: FaultMode | null) => void;
  onSelectStage: (step: number) => void;
  onRunPipeline: () => void;
  onResetRun: () => void;
  onRunFaultProbe: () => void;
  onRefreshChanges: () => void;
  onRefreshAudit: () => void;
  onSubmitReview: (changeId: string, payload: ChangeReviewRequest) => Promise<boolean>;
  onResumeRetry: () => void;
  onClearFaultAndResume: () => void;
  onDismissError: () => void;
  onJumpToSource: (target: SourceJumpTarget) => void;
  onSelectSourceFile: (filename: string) => void;
  onClearHighlight: () => void;
  onOpenEvidenceStage: (step: number) => void;
}

/**
 * View 2 — Verification Workspace styled in the cohesive burgundy & warm-champagne
 * design system: run header, execution CTA, collapsible Advanced Settings,
 * 3-stage verification progress, and organised COBOL/Copybook/Java Source Explorer.
 */
export function VerificationWorkspaceView({
  selectedModule,
  selectedBaseline,
  enableRepair,
  compareLegacy,
  selectedFaultMode,
  currentStage,
  run,
  rules,
  changes,
  parityResults,
  audit,
  auditPending,
  reviewStates,
  isExecuting,
  isRefreshing,
  isProbing,
  executionPhaseLabel,
  probeResult,
  errorState,
  retryAction,
  retryableBannerPayload,
  completedStages,
  pendingStages,
  errorStages,
  stageStatusLabels,
  activeSourceFile,
  highlightedTarget,
  sourceJumpNotice,
  sourceViewerRef,
  onNavigate,
  onSelectModule,
  onSelectBaseline,
  onToggleCompareLegacy,
  onToggleEnableRepair,
  onSelectFaultMode,
  onSelectStage,
  onRunPipeline,
  onResetRun,
  onRunFaultProbe,
  onRefreshChanges,
  onRefreshAudit,
  onSubmitReview,
  onResumeRetry,
  onClearFaultAndResume,
  onDismissError,
  onJumpToSource,
  onSelectSourceFile,
  onClearHighlight,
  onOpenEvidenceStage,
}: VerificationWorkspaceViewProps) {
  const [advancedOpen, setAdvancedOpen] = useState(false);
  const [selectedJavaChangeId, setSelectedJavaChangeId] = useState<string | null>(null);

  const activeSample = BUNDLED_COBOL_SAMPLES[selectedModule];

  const javaChanges = useMemo(
    () => changes.filter((item) => Boolean(item.java_code && item.java_code.trim())),
    [changes],
  );

  useEffect(() => {
    if (
      selectedJavaChangeId &&
      !javaChanges.some((item) => item.change_id === selectedJavaChangeId)
    ) {
      setSelectedJavaChangeId(null);
    }
  }, [selectedJavaChangeId, javaChanges]);

  useEffect(() => {
    if (highlightedTarget) {
      setSelectedJavaChangeId(null);
    }
  }, [highlightedTarget]);

  const resolvedCobolSource = useMemo(
    () =>
      resolveBundledSource(activeSourceFile) ?? {
        filename: activeSample.filename,
        subtitle: activeSample.subtitle,
        source: activeSample.source,
        isCopybook: false,
      },
    [activeSourceFile, activeSample],
  );

  const activeJavaChange = useMemo(
    () => javaChanges.find((c) => c.change_id === selectedJavaChangeId) ?? null,
    [javaChanges, selectedJavaChangeId],
  );

  const displayedSourceText = activeJavaChange
    ? activeJavaChange.java_code
    : resolvedCobolSource.source;
  const displayedFilename = activeJavaChange
    ? `${activeJavaChange.java_class || activeJavaChange.change_id}.java`
    : resolvedCobolSource.filename;
  const displayedLanguage = activeJavaChange ? 'java' : 'plaintext';
  const displayedLineCount = useMemo(
    () => displayedSourceText.split(/\r?\n/).length,
    [displayedSourceText],
  );

  const activeStageMeta =
    EVIDENCE_STAGES.find((s) => s.step === currentStage) ?? EVIDENCE_STAGES[0];

  const isHighlightedCobolMatch =
    !activeJavaChange &&
    highlightedTarget &&
    highlightedTarget.file.toUpperCase() === resolvedCobolSource.filename.toUpperCase();

  return (
    <div className="flex flex-col gap-4">
      {/* Workspace identity and run context */}
      <section className="cv-view-enter flex flex-col gap-4 rounded-2xl border border-slate-700 bg-slate-900/95 p-4 shadow-xl shadow-black/20 sm:flex-row sm:items-center sm:justify-between">
        <div className="space-y-1.5">
          <button
            type="button"
            onClick={() => onNavigate('overview')}
            className="inline-flex items-center gap-1 text-xs font-medium text-slate-400 transition hover:text-slate-100"
          >
            <ArrowLeft className="h-3.5 w-3.5" />
            Back to Overview
          </button>

          <div className="flex flex-wrap items-center gap-2.5">
            <h1 className="font-sans text-2xl font-semibold tracking-tight text-slate-50">
              Verification Workspace
            </h1>
            <span className="rounded-full border border-teal-400/40 bg-teal-950/70 px-2.5 py-0.5 font-mono text-xs font-semibold text-teal-200">
              {selectedModule}
            </span>
            {run ? (
              <span className={`rounded-full border px-2.5 py-0.5 font-mono text-xs font-medium ${run.status === 'failed' ? 'border-rose-500/40 bg-rose-950/60 text-rose-200' : 'border-slate-700 bg-slate-950 text-slate-300'}`}>
                run: {run.run_id} · {run.status} · {run.repair_attempts ?? 0} repair attempts
              </span>
            ) : (
              <span className="rounded-full border border-slate-700 bg-slate-950 px-2.5 py-0.5 font-mono text-xs text-slate-400">
                No active run
              </span>
            )}
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {run && (
            <button
              type="button"
              onClick={() => onNavigate('evidence')}
              className="group inline-flex items-center gap-1.5 rounded-lg border border-slate-700 bg-slate-800 px-3.5 py-2 text-xs font-semibold text-slate-100 transition-colors duration-200 hover:bg-slate-700"
            >
              Inspect Evidence &amp; Audit
              <ArrowRight className="h-3.5 w-3.5 transition-transform duration-200 group-hover:translate-x-1" />
            </button>
          )}
        </div>
      </section>

      {/* Module Selector */}
      <ScrollReveal direction="up" delayMs={80}>
        <SampleSelector
          selectedModule={selectedModule}
          disabled={isExecuting}
          onSelectModule={onSelectModule}
        />
      </ScrollReveal>

      {/* D & E. Primary Execution Controls + Collapsible Advanced Settings */}
      <ScrollReveal direction="up" delayMs={160}>
        <section
          aria-label="Verification Execution Controls"
          className="flex flex-col gap-4 rounded-2xl border border-slate-700 bg-slate-900/90 p-5 shadow-lg shadow-black/20"
        >
        <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
          <div className="space-y-1">
            <h2 className="text-sm font-semibold text-slate-50">Run verification pipeline</h2>
            <p className="text-xs leading-relaxed text-slate-400">
              Creates a run (<code className="font-mono text-[#F5DABF]">POST /api/runs</code>) and
              executes Stages 1–3 (
              <code className="font-mono text-[#F5DABF]">POST /api/runs/{'{run_id}'}/execute</code>)
              for <span className="font-mono font-semibold text-[#FFF9F2]">{selectedModule}</span>{' '}
              using baseline <span className="font-mono font-semibold text-[#F5DABF]">{selectedBaseline}</span>.
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2.5">
            {run && (
              <button
                type="button"
                disabled={isExecuting}
                onClick={onResetRun}
                className="inline-flex items-center gap-1.5 rounded-lg border border-[#F5DABF]/25 bg-[#560F16] px-3.5 py-2 text-xs font-medium text-[#FFF9F2] transition hover:bg-[#5E161E] disabled:opacity-50"
              >
                <RotateCcw className="h-3.5 w-3.5" />
                Reset Run
              </button>
            )}

            <button
              type="button"
              disabled={isExecuting}
              onClick={onRunPipeline}
              className="inline-flex items-center gap-2 whitespace-nowrap rounded-lg bg-teal-300 px-4 py-2 text-xs font-semibold text-slate-950 shadow-sm transition-colors duration-200 hover:bg-teal-200 active:scale-[0.98] disabled:cursor-not-allowed disabled:opacity-50"
            >
              <Play className="h-3.5 w-3.5" />
              {isExecuting ? 'Executing…' : `Create & Execute ${selectedModule}`}
            </button>
          </div>
        </div>

        {/* Progressive disclosure toggle */}
        <div className="border-t border-slate-800 pt-3">
          <button
            type="button"
            aria-expanded={advancedOpen}
            onClick={() => setAdvancedOpen((prev) => !prev)}
            className="inline-flex items-center gap-2 rounded-lg border border-slate-700 bg-slate-800 px-3 py-1.5 text-xs font-medium text-slate-100 transition hover:bg-slate-700"
          >
            <SlidersHorizontal className="h-3.5 w-3.5 text-[#F5DABF]" />
            <span>Advanced Settings</span>
            <span className="font-mono text-[11px] text-[#CFA69F]">
              ({selectedBaseline} · compare_legacy={String(compareLegacy)} · repair=
              {String(enableRepair)}
              {selectedFaultMode ? ` · fault=${selectedFaultMode}` : ''})
            </span>
            {advancedOpen ? (
              <ChevronUp className="h-3.5 w-3.5 text-[#CFA69F]" />
            ) : (
              <ChevronDown className="h-3.5 w-3.5 text-[#CFA69F]" />
            )}
          </button>

          {(advancedOpen || retryableBannerPayload !== null) && (
            <div className="mt-3 space-y-4 rounded-xl border border-[#F5DABF]/15 bg-[#3D0910] p-4">
              {advancedOpen && (
                <div className="flex flex-wrap items-center gap-3">
                  <div className="flex items-center gap-2 rounded-lg border border-[#F5DABF]/25 bg-[#33080D] px-3 py-1.5">
                    <label
                      htmlFor="baseline-arm-select"
                      className="text-xs font-medium text-[#DFBDBA]"
                    >
                      Baseline Arm
                    </label>
                    <select
                      id="baseline-arm-select"
                      aria-label="Select Baseline Arm"
                      disabled={isExecuting}
                      value={selectedBaseline}
                      onChange={(e) =>
                        onSelectBaseline(e.target.value as RunResponse['baseline'])
                      }
                      className="bg-transparent font-mono text-xs font-semibold text-[#FFF9F2] focus:outline-none disabled:opacity-50"
                    >
                      <option className="bg-[#33080D]" value="B2">
                        B2 (CodeVouch Evidence Chain)
                      </option>
                      <option className="bg-[#33080D]" value="B1">
                        B1 (Compiler Retry)
                      </option>
                      <option className="bg-[#33080D]" value="B0">
                        B0 (One-Shot)
                      </option>
                    </select>
                  </div>

                  <label className="inline-flex cursor-pointer items-center gap-2 rounded-lg border border-[#F5DABF]/25 bg-[#33080D] px-3 py-1.5 text-xs text-[#FFF9F2]">
                    <input
                      type="checkbox"
                      checked={compareLegacy}
                      disabled={isExecuting}
                      onChange={(e) => onToggleCompareLegacy(e.target.checked)}
                      className="h-3.5 w-3.5 rounded border-[#F5DABF]/40 bg-[#4A0D14] text-[#F5DABF] focus:ring-[#F5DABF]"
                    />
                    <span className="font-mono">compare_legacy</span>
                  </label>

                  <label className="inline-flex cursor-pointer items-center gap-2 rounded-lg border border-[#F5DABF]/25 bg-[#33080D] px-3 py-1.5 text-xs text-[#FFF9F2]">
                    <input
                      type="checkbox"
                      checked={enableRepair}
                      disabled={isExecuting}
                      onChange={(e) => onToggleEnableRepair(e.target.checked)}
                      className="h-3.5 w-3.5 rounded border-[#F5DABF]/40 bg-[#4A0D14] text-[#F5DABF] focus:ring-[#F5DABF]"
                    />
                    <span className="font-mono">enable_repair</span>
                  </label>
                </div>
              )}

              <FaultRecoveryPanel
                selectedFaultMode={selectedFaultMode}
                activeRunId={run?.run_id ?? null}
                isBusy={isExecuting || isRefreshing}
                isProbing={isProbing}
                probeResult={probeResult}
                retryableError={retryableBannerPayload}
                onSelectFaultMode={onSelectFaultMode}
                onRunFaultProbe={onRunFaultProbe}
                onResumeRetry={onResumeRetry}
                onClearFaultAndResume={onClearFaultAndResume}
              />
            </div>
          )}
        </div>
        </section>
      </ScrollReveal>

      {/* F. Execution feedback */}
      {errorState && (
        <InvalidInputState
          status={errorState.status}
          code={errorState.code}
          message={errorState.message}
          retryable={errorState.retryable}
          attempt={errorState.attempt}
          rawDetail={errorState.rawDetail}
          onRetry={retryAction?.handler}
          retryLabel={retryAction?.label}
          onReset={onDismissError}
          resetLabel="Dismiss Error"
        />
      )}

      {isExecuting ? (
        <LoadingState
          title={executionPhaseLabel || `Executing ${selectedModule}…`}
          description="The backend is executing the verification pipeline. Stage states update from returned rules, parity results, and ChangeUnits; no unreported per-stage progress is implied."
        />
      ) : (
        <ReadyState
          title={
            run
              ? run.status === 'failed'
                ? `Run ${run.run_id} failed`
                : run.status === 'completed'
                  ? `Run ${run.run_id} completed`
                  : `Run ${run.run_id} ${run.status}`
              : `Not started — ${activeSample.filename}`
          }
          description={
            run
              ? `${rules.length} extracted rules · ${parityResults.length} parity records · ${changes.length} ChangeUnits. Inspect each stage below; a completed pipeline does not by itself confirm parity.`
              : `Bundled read-only ${activeSample.filename} (${activeSample.source.split(/\r?\n/).length} lines) is loaded. Create and execute a run to begin.`
          }
          badgeText={run ? `pipeline: ${run.status}` : 'Not started'}
          tone={run?.status === 'failed' ? 'error' : 'neutral'}
        />
      )}

      {/* B. Three-stage Verification Progress */}
      <ScrollReveal direction="up" delayMs={80}>
        <section aria-label="Verification Progress" className="flex flex-col gap-3">
        <div className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
          <div className="flex items-center gap-2 text-sm font-semibold text-slate-100">
            <Layers className="h-4 w-4 text-teal-300" />
            <span>Three-stage verification workflow</span>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <button
              type="button"
              onClick={() => onSelectStage(Math.max(1, currentStage - 1))}
              disabled={currentStage === 1}
              className="inline-flex items-center gap-1 rounded-lg border border-slate-700 bg-slate-800 px-2.5 py-1 text-xs font-medium text-slate-100 transition hover:bg-slate-700 disabled:cursor-not-allowed disabled:opacity-40"
            >
              <ArrowLeft className="h-3.5 w-3.5" />
              Prev
            </button>
            <button
              type="button"
              onClick={() => onSelectStage(Math.min(EVIDENCE_STAGES.length, currentStage + 1))}
              disabled={currentStage === EVIDENCE_STAGES.length}
              className="inline-flex items-center gap-1 rounded-lg border border-slate-700 bg-slate-800 px-2.5 py-1 text-xs font-medium text-slate-100 transition hover:bg-slate-700 disabled:cursor-not-allowed disabled:opacity-40"
            >
              Next
              <ArrowRight className="h-3.5 w-3.5" />
            </button>
          </div>
        </div>

        <StageStepper
          stages={EVIDENCE_STAGES}
          currentStage={currentStage}
          completedStages={completedStages}
          pendingStages={pendingStages}
          errorStages={errorStages}
          stageStatusLabels={stageStatusLabels}
          onSelectStage={onSelectStage}
        />

        </section>
      </ScrollReveal>

      <section aria-label={`Stage ${currentStage} evidence`} className="rounded-2xl border border-slate-700/80 bg-slate-950/80 p-4 shadow-xl shadow-black/20 sm:p-5">
        <div className="mb-4 flex flex-wrap items-center justify-between gap-3 border-b border-slate-800 pb-4">
          <div>
            <p className="font-mono text-[11px] font-semibold uppercase tracking-[0.16em] text-teal-300">Stage {activeStageMeta.step} evidence</p>
            <h2 className="mt-1 text-lg font-semibold text-slate-50">{activeStageMeta.title}</h2>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <button
              type="button"
              onClick={() => onOpenEvidenceStage(currentStage)}
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-700 bg-slate-900 px-3 py-1.5 text-xs font-medium text-slate-200 transition hover:bg-slate-800"
            >
              Full audit view
              <ArrowRight className="h-3.5 w-3.5" />
            </button>
          {run && (
            <span className="rounded-full border border-slate-700 bg-slate-900 px-3 py-1 font-mono text-[11px] text-slate-300">
              {rules.length} rules · {parityResults.length} parity records · {changes.length} changes
            </span>
          )}
          </div>
        </div>
        {currentStage === 1 && (
          <Stage1RulesPanel run={run} rules={rules} audit={audit} onJumpToSource={onJumpToSource} />
        )}
        {currentStage === 2 && (
          <Stage2ParityPanel
            run={run}
            parityResults={parityResults}
            audit={audit}
            compareLegacyEnabled={compareLegacy}
            onJumpToSource={onJumpToSource}
          />
        )}
        {currentStage === 3 && (
          <Stage3TranslationPanel
            run={run}
            rules={rules}
            changes={changes}
            audit={audit}
            auditPending={auditPending}
            compareLegacyEnabled={compareLegacy}
            reviewStates={reviewStates}
            isRefreshing={isRefreshing}
            isExecuting={isExecuting}
            onJumpToSource={onJumpToSource}
            onRefreshChanges={onRefreshChanges}
            onRefreshAudit={onRefreshAudit}
            onSubmitReview={onSubmitReview}
          />
        )}
      </section>

      {/* C. Source Explorer */}
      <ScrollReveal direction="up" delayMs={140}>
        <section
          ref={sourceViewerRef}
          aria-label="Source Explorer"
          className="flex flex-col gap-3 rounded-2xl border border-slate-700 bg-slate-900/90 p-5 shadow-lg shadow-black/20"
        >
        <div className="flex flex-col gap-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex flex-wrap items-center gap-2">
              <Code2 className="h-4 w-4 text-teal-300" />
              <h2 className="text-sm font-semibold text-slate-50">Source comparison</h2>
              <span className="font-mono text-xs font-medium text-slate-300">
                {displayedFilename}
              </span>
              <span className="rounded border border-slate-700 bg-slate-950 px-2 py-0.5 font-mono text-[11px] text-slate-400">
                {displayedLineCount} lines
              </span>
              <span className="rounded-full border border-teal-700 bg-teal-950/70 px-2.5 py-0.5 text-[11px] font-medium text-teal-200">
                {activeJavaChange
                  ? `Generated Java (${activeJavaChange.change_id})`
                  : resolvedCobolSource.isCopybook
                    ? 'Copybook (Read-Only)'
                    : 'COBOL Program (Read-Only)'}
              </span>
            </div>

            {highlightedTarget && (
              <div className="flex items-center gap-2">
                <span className="inline-flex items-center gap-1 rounded-full border border-[#F5DABF]/35 bg-[#3D0910] px-2.5 py-0.5 font-mono text-[11px] font-medium text-[#F5DABF]">
                  <LocateFixed className="h-3 w-3" />
                  {highlightedTarget.file}:{highlightedTarget.start}
                  {highlightedTarget.end && highlightedTarget.end !== highlightedTarget.start
                    ? `-${highlightedTarget.end}`
                    : ''}
                  {highlightedTarget.label ? ` · ${highlightedTarget.label}` : ''}
                </span>
                <button
                  type="button"
                  onClick={onClearHighlight}
                  className="rounded-lg border border-slate-700 bg-slate-800 px-2.5 py-1 text-[11px] font-medium text-slate-100 hover:bg-slate-700"
                >
                  Clear Highlight
                </button>
              </div>
            )}
          </div>

          <div className="grid grid-cols-1 gap-3 rounded-xl border border-slate-800 bg-slate-950 p-3 md:grid-cols-3">
            <div className="space-y-1.5">
              <div className="font-mono text-[10px] font-semibold uppercase tracking-wider text-[#CFA69F]">
                COBOL Source
              </div>
              <div className="flex flex-wrap gap-1.5">
                <button
                  type="button"
                  onClick={() => {
                    setSelectedJavaChangeId(null);
                    onSelectSourceFile(activeSample.filename);
                  }}
                  className={`rounded-md border px-2.5 py-1 font-mono text-xs transition ${
                    !activeJavaChange &&
                    resolvedCobolSource.filename.toUpperCase() ===
                      activeSample.filename.toUpperCase()
                      ? 'border-teal-300 bg-teal-300 font-semibold text-slate-950'
                      : 'border-slate-700 bg-slate-950 text-slate-300 hover:bg-slate-800'
                  }`}
                >
                  {activeSample.filename}
                </button>
              </div>
            </div>

            <div className="space-y-1.5">
              <div className="font-mono text-[10px] font-semibold uppercase tracking-wider text-[#CFA69F]">
                Copybooks ({activeSample.copybooks.length})
              </div>
              <div className="flex flex-wrap gap-1.5">
                {activeSample.copybooks.map((copybook) => {
                  const isActive =
                    !activeJavaChange &&
                    resolvedCobolSource.filename.toUpperCase() === copybook.toUpperCase();
                  return (
                    <button
                      key={copybook}
                      type="button"
                      onClick={() => {
                        setSelectedJavaChangeId(null);
                        onSelectSourceFile(copybook);
                      }}
                      className={`rounded-md border px-2.5 py-1 font-mono text-xs transition ${
                        isActive
                          ? 'border-teal-300 bg-teal-300 font-semibold text-slate-950'
                          : 'border-slate-700 bg-slate-950 text-slate-300 hover:bg-slate-800'
                      }`}
                    >
                      {copybook}
                    </button>
                  );
                })}
              </div>
            </div>

            <div className="space-y-1.5">
              <div className="font-mono text-[10px] font-semibold uppercase tracking-wider text-[#CFA69F]">
                Java Translation ({javaChanges.length})
              </div>
              {javaChanges.length === 0 ? (
                <p className="text-xs text-[#C89D95]">Available after run execution.</p>
              ) : (
                <div className="flex flex-wrap gap-1.5">
                  {javaChanges.map((change) => {
                    const isActive = activeJavaChange?.change_id === change.change_id;
                    return (
                      <button
                        key={change.change_id}
                        type="button"
                        onClick={() => setSelectedJavaChangeId(change.change_id)}
                        className={`rounded-md border px-2.5 py-1 font-mono text-xs transition ${
                          isActive
                            ? 'border-teal-300 bg-teal-300 font-semibold text-slate-950'
                            : 'border-slate-700 bg-slate-950 text-slate-300 hover:bg-slate-800'
                        }`}
                      >
                        {change.java_class || change.change_id}.java
                      </button>
                    );
                  })}
                </div>
              )}
            </div>
          </div>

          {sourceJumpNotice && (
            <p className="rounded-lg border border-amber-300/35 bg-[#5C2511]/70 px-3 py-2 text-xs text-amber-200">
              {sourceJumpNotice}
            </p>
          )}
        </div>

        <div className="grid min-w-0 grid-cols-1 gap-3 xl:grid-cols-2">
          <section aria-label="COBOL source" className="min-w-0 overflow-hidden rounded-xl border border-slate-700 bg-slate-900">
            <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-800 px-3.5 py-2.5">
              <div>
                <p className="text-xs font-semibold text-slate-100">COBOL source</p>
                <p className="font-mono text-[11px] text-slate-400">{resolvedCobolSource.filename} · {resolvedCobolSource.source.split(/\r?\n/).length} lines</p>
              </div>
              <span className="rounded-md border border-slate-700 bg-slate-950 px-2 py-1 text-[10px] font-medium text-slate-300">
                {resolvedCobolSource.isCopybook ? 'Copybook · Read-only' : 'Program · Read-only'}
              </span>
            </div>
            <CodeEditor
              value={resolvedCobolSource.source}
              language="plaintext"
              theme="vs-dark"
              height="380px"
              readOnly
              highlightedRange={
                isHighlightedCobolMatch && highlightedTarget
                  ? { startLine: highlightedTarget.start, endLine: highlightedTarget.end }
                  : null
              }
              highlightTone={highlightedTarget?.tone ?? 'info'}
            />
          </section>

          <section aria-label="Generated Java source" className="min-w-0 overflow-hidden rounded-xl border border-slate-700 bg-slate-900">
            <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-800 px-3.5 py-2.5">
              <div>
                <p className="text-xs font-semibold text-slate-100">Generated Java</p>
                <p className="font-mono text-[11px] text-slate-400">
                  {activeJavaChange ? `${displayedFilename} · ${displayedLineCount} lines` : 'Available when a ChangeUnit includes Java output'}
                </p>
                <p className="mt-1 text-[10px] text-slate-500">No source-line mapping is inferred; use the evidence references.</p>
              </div>
              {activeJavaChange && (
                <span className="rounded-md border border-teal-800 bg-teal-950/70 px-2 py-1 font-mono text-[10px] font-medium text-teal-200">
                  {activeJavaChange.change_id}
                </span>
              )}
            </div>
            {activeJavaChange ? (
              <CodeEditor
                value={displayedSourceText}
                language={displayedLanguage}
                theme="vs-dark"
                height="380px"
                readOnly
              />
            ) : (
              <div className="flex h-[380px] items-center justify-center px-6 text-center text-sm leading-relaxed text-slate-400">
                Execute a verification run to inspect generated Java beside the selected COBOL source.
              </div>
            )}
          </section>
        </div>
        </section>
      </ScrollReveal>
    </div>
  );
}

export default VerificationWorkspaceView;
