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
import StageStepper from '@/components/StageStepper';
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
  ChangeUnit,
  ExtractedRule,
  FaultMode,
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
  onResumeRetry: () => void;
  onClearFaultAndResume: () => void;
  onDismissError: () => void;
  onSelectSourceFile: (filename: string) => void;
  onClearHighlight: () => void;
  onOpenEvidenceStage: (step: number) => void;
}

/**
 * View 2 — Verification Workspace providing focused run controls, progressive
 * disclosure for Advanced Settings & C12 Fault Injection, 3-stage progress, and
 * organised COBOL / Copybook / Java source exploration in Monaco.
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
  onResumeRetry,
  onClearFaultAndResume,
  onDismissError,
  onSelectSourceFile,
  onClearHighlight,
  onOpenEvidenceStage,
}: VerificationWorkspaceViewProps) {
  const [advancedOpen, setAdvancedOpen] = useState(false);
  const [selectedJavaChangeId, setSelectedJavaChangeId] = useState<string | null>(null);

  const activeSample = BUNDLED_COBOL_SAMPLES[selectedModule];

  // Ensure Java selection remains valid when changes update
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

  // If caller jumps to a COBOL/copybook line, exit Java preview automatically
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
    <div className="flex flex-col gap-6">
      {/* A. Workspace header */}
      <section className="flex flex-col gap-4 rounded-2xl border border-slate-200 bg-white p-5 shadow-sm sm:flex-row sm:items-center sm:justify-between">
        <div className="space-y-1.5">
          <button
            type="button"
            onClick={() => onNavigate('overview')}
            className="inline-flex items-center gap-1 text-xs font-medium text-slate-500 transition hover:text-slate-900"
          >
            <ArrowLeft className="h-3.5 w-3.5" />
            Back to Overview
          </button>

          <div className="flex flex-wrap items-center gap-2.5">
            <h1 className="text-xl font-semibold tracking-tight text-slate-900">
              Verification Workspace
            </h1>
            <span className="rounded-full border border-blue-200 bg-blue-50 px-2.5 py-0.5 font-mono text-xs font-semibold text-blue-800">
              {selectedModule}
            </span>
            {run ? (
              <span className="rounded-full border border-emerald-200 bg-emerald-50 px-2.5 py-0.5 font-mono text-xs font-medium text-emerald-700">
                run: {run.run_id} · {run.status}
              </span>
            ) : (
              <span className="rounded-full border border-slate-200 bg-slate-50 px-2.5 py-0.5 font-mono text-xs text-slate-600">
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
              className="inline-flex items-center gap-1.5 rounded-lg border border-blue-200 bg-blue-50 px-3.5 py-2 text-xs font-medium text-blue-800 transition hover:bg-blue-100"
            >
              Inspect Results &amp; Evidence
              <ArrowRight className="h-3.5 w-3.5" />
            </button>
          )}
        </div>
      </section>

      {/* Module Selector */}
      <SampleSelector
        selectedModule={selectedModule}
        disabled={isExecuting}
        onSelectModule={onSelectModule}
      />

      {/* D & E. Primary Execution Controls + Collapsible Advanced Settings */}
      <section
        aria-label="Verification Execution Controls"
        className="flex flex-col gap-4 rounded-2xl border border-slate-200 bg-white p-5 shadow-sm"
      >
        <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
          <div className="space-y-1">
            <h2 className="text-sm font-semibold text-slate-900">Run Verification Pipeline</h2>
            <p className="text-xs text-slate-600">
              Creates a run (<code className="font-mono">POST /api/runs</code>) and executes Stages
              1–3 (<code className="font-mono">POST /api/runs/{'{run_id}'}/execute</code>) for{' '}
              <span className="font-mono font-semibold text-slate-900">{selectedModule}</span>{' '}
              using baseline <span className="font-mono font-semibold">{selectedBaseline}</span>.
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2.5">
            {run && (
              <button
                type="button"
                disabled={isExecuting}
                onClick={onResetRun}
                className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3.5 py-2 text-xs font-medium text-slate-700 transition hover:bg-slate-50 disabled:opacity-50"
              >
                <RotateCcw className="h-3.5 w-3.5" />
                Reset Run
              </button>
            )}

            <button
              type="button"
              disabled={isExecuting}
              onClick={onRunPipeline}
              className="inline-flex items-center gap-2 rounded-lg bg-blue-600 px-4 py-2 text-xs font-semibold text-white shadow-sm transition hover:bg-blue-700 disabled:cursor-not-allowed disabled:opacity-50"
            >
              <Play className="h-3.5 w-3.5" />
              {isExecuting ? 'Executing…' : `Create & Execute ${selectedModule}`}
            </button>
          </div>
        </div>

        {/* Progressive disclosure toggle */}
        <div className="border-t border-slate-100 pt-3">
          <button
            type="button"
            aria-expanded={advancedOpen}
            onClick={() => setAdvancedOpen((prev) => !prev)}
            className="inline-flex items-center gap-2 rounded-lg border border-slate-200 bg-slate-50 px-3 py-1.5 text-xs font-medium text-slate-700 transition hover:bg-slate-100"
          >
            <SlidersHorizontal className="h-3.5 w-3.5 text-slate-500" />
            <span>Advanced Settings</span>
            <span className="font-mono text-[11px] text-slate-500">
              ({selectedBaseline} · compare_legacy={String(compareLegacy)} · repair=
              {String(enableRepair)}
              {selectedFaultMode ? ` · fault=${selectedFaultMode}` : ''})
            </span>
            {advancedOpen ? (
              <ChevronUp className="h-3.5 w-3.5 text-slate-500" />
            ) : (
              <ChevronDown className="h-3.5 w-3.5 text-slate-500" />
            )}
          </button>

          {(advancedOpen || retryableBannerPayload !== null) && (
            <div className="mt-3 space-y-4 rounded-xl border border-slate-200 bg-slate-50/50 p-4">
              {advancedOpen && (
                <div className="flex flex-wrap items-center gap-3">
                  <div className="flex items-center gap-2 rounded-lg border border-slate-200 bg-white px-3 py-1.5">
                    <label
                      htmlFor="baseline-arm-select"
                      className="text-xs font-medium text-slate-600"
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
                      className="font-mono text-xs font-semibold text-slate-900 focus:outline-none disabled:opacity-50"
                    >
                      <option value="B2">B2 (CodeVouch Evidence Chain)</option>
                      <option value="B1">B1 (Compiler Retry)</option>
                      <option value="B0">B0 (One-Shot)</option>
                    </select>
                  </div>

                  <label className="inline-flex cursor-pointer items-center gap-2 rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs text-slate-800">
                    <input
                      type="checkbox"
                      checked={compareLegacy}
                      disabled={isExecuting}
                      onChange={(e) => onToggleCompareLegacy(e.target.checked)}
                      className="h-3.5 w-3.5 rounded border-slate-300 text-blue-600 focus:ring-blue-500"
                    />
                    <span className="font-mono">compare_legacy</span>
                  </label>

                  <label className="inline-flex cursor-pointer items-center gap-2 rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs text-slate-800">
                    <input
                      type="checkbox"
                      checked={enableRepair}
                      disabled={isExecuting}
                      onChange={(e) => onToggleEnableRepair(e.target.checked)}
                      className="h-3.5 w-3.5 rounded border-slate-300 text-blue-600 focus:ring-blue-500"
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
          description="Waiting for backend Stage 1 rule extraction, Stage 2 behaviour comparison, and Stage 3 Java BigDecimal translation."
        />
      ) : (
        <ReadyState
          title={
            run
              ? `Run ${run.run_id} — ${run.status.toUpperCase()}`
              : `Ready — ${activeSample.filename}`
          }
          description={
            run
              ? `Module ${run.module} · ${rules.length} extracted rules · ${changes.length} ChangeUnits. Open Results & Evidence to inspect diffs and review changes.`
              : `Bundled read-only ${activeSample.filename} (${activeSample.source.split(/\r?\n/).length} lines) loaded. Click Create & Execute ${selectedModule} to run.`
          }
          badgeText={run ? `status: ${run.status}` : 'Ready'}
        />
      )}

      {/* B. Three-stage Verification Progress */}
      <section aria-label="Verification Progress" className="flex flex-col gap-3">
        <div className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
          <div className="flex items-center gap-2 text-sm font-semibold text-slate-900">
            <Layers className="h-4 w-4 text-blue-600" />
            <span>Verification Stages (1. Understand · 2. Verify · 3. Review)</span>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <button
              type="button"
              onClick={() => onSelectStage(Math.max(1, currentStage - 1))}
              disabled={currentStage === 1}
              className="inline-flex items-center gap-1 rounded-lg border border-slate-200 bg-white px-2.5 py-1 text-xs font-medium text-slate-700 transition hover:bg-slate-50 disabled:cursor-not-allowed disabled:opacity-40"
            >
              <ArrowLeft className="h-3.5 w-3.5" />
              Prev
            </button>
            <button
              type="button"
              onClick={() => onSelectStage(Math.min(EVIDENCE_STAGES.length, currentStage + 1))}
              disabled={currentStage === EVIDENCE_STAGES.length}
              className="inline-flex items-center gap-1 rounded-lg border border-slate-200 bg-white px-2.5 py-1 text-xs font-medium text-slate-700 transition hover:bg-slate-50 disabled:cursor-not-allowed disabled:opacity-40"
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

        <div className="flex flex-col gap-3 rounded-xl border border-slate-200 bg-white p-4 shadow-sm sm:flex-row sm:items-center sm:justify-between">
          <div>
            <p className="text-xs font-semibold uppercase tracking-wider text-slate-500">
              Selected Stage {activeStageMeta.step}: {activeStageMeta.title}
            </p>
            <p className="mt-0.5 text-xs text-slate-600">{activeStageMeta.description}</p>
          </div>

          <button
            type="button"
            onClick={() => onOpenEvidenceStage(currentStage)}
            className="inline-flex w-fit shrink-0 items-center gap-1.5 rounded-lg border border-slate-200 bg-slate-50 px-3.5 py-2 text-xs font-medium text-slate-800 transition hover:bg-slate-100"
          >
            Open Stage {activeStageMeta.step} in Results &amp; Evidence
            <ArrowRight className="h-3.5 w-3.5" />
          </button>
        </div>
      </section>

      {/* C. Source Explorer: COBOL source, Copybooks, and Java source */}
      <section
        ref={sourceViewerRef}
        aria-label="Source Explorer"
        className="flex flex-col gap-3 rounded-2xl border border-slate-200 bg-white p-5 shadow-sm"
      >
        <div className="flex flex-col gap-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex flex-wrap items-center gap-2">
              <Code2 className="h-4 w-4 text-blue-600" />
              <h2 className="text-sm font-semibold text-slate-900">Source Explorer</h2>
              <span className="font-mono text-xs font-medium text-slate-700">
                {displayedFilename}
              </span>
              <span className="rounded border border-slate-200 bg-slate-50 px-2 py-0.5 font-mono text-[11px] text-slate-600">
                {displayedLineCount} lines
              </span>
              <span className="rounded-full border border-emerald-200 bg-emerald-50 px-2.5 py-0.5 text-[11px] font-medium text-emerald-700">
                {activeJavaChange
                  ? `Generated Java (${activeJavaChange.change_id})`
                  : resolvedCobolSource.isCopybook
                    ? 'Copybook (Read-Only)'
                    : 'COBOL Program (Read-Only)'}
              </span>
            </div>

            {highlightedTarget && (
              <div className="flex items-center gap-2">
                <span className="inline-flex items-center gap-1 rounded-full border border-blue-200 bg-blue-50 px-2.5 py-0.5 font-mono text-[11px] font-medium text-blue-800">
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
                  className="rounded-lg border border-slate-200 bg-white px-2.5 py-1 text-[11px] font-medium text-slate-700 hover:bg-slate-50"
                >
                  Clear Highlight
                </button>
              </div>
            )}
          </div>

          {/* Organized source category tabs */}
          <div className="grid grid-cols-1 gap-3 rounded-xl border border-slate-200 bg-slate-50/70 p-3 md:grid-cols-3">
            <div className="space-y-1.5">
              <div className="font-mono text-[10px] font-semibold uppercase tracking-wider text-slate-500">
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
                      ? 'border-blue-600 bg-blue-600 font-semibold text-white'
                      : 'border-slate-200 bg-white text-slate-700 hover:bg-slate-100'
                  }`}
                >
                  {activeSample.filename}
                </button>
              </div>
            </div>

            <div className="space-y-1.5">
              <div className="font-mono text-[10px] font-semibold uppercase tracking-wider text-slate-500">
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
                          ? 'border-blue-600 bg-blue-600 font-semibold text-white'
                          : 'border-slate-200 bg-white text-slate-700 hover:bg-slate-100'
                      }`}
                    >
                      {copybook}
                    </button>
                  );
                })}
              </div>
            </div>

            <div className="space-y-1.5">
              <div className="font-mono text-[10px] font-semibold uppercase tracking-wider text-slate-500">
                Java Translation ({javaChanges.length})
              </div>
              {javaChanges.length === 0 ? (
                <p className="text-xs text-slate-500">Available after run execution.</p>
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
                            ? 'border-blue-600 bg-blue-600 font-semibold text-white'
                            : 'border-slate-200 bg-white text-slate-700 hover:bg-slate-100'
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
            <p className="rounded-lg border border-amber-200 bg-amber-50 px-3 py-2 text-xs text-amber-800">
              {sourceJumpNotice}
            </p>
          )}
        </div>

        {/* Monaco remains vs-dark inside light enterprise card */}
        <CodeEditor
          value={displayedSourceText}
          language={displayedLanguage}
          theme="vs-dark"
          height="420px"
          readOnly
          highlightedRange={
            isHighlightedCobolMatch && highlightedTarget
              ? {
                  startLine: highlightedTarget.start,
                  endLine: highlightedTarget.end,
                }
              : null
          }
          highlightTone={highlightedTarget?.tone ?? 'info'}
        />
      </section>
    </div>
  );
}

export default VerificationWorkspaceView;
