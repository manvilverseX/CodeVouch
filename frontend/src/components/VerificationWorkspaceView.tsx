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
    <div className="flex flex-col gap-6">
      {/* A. Workspace header */}
      <section className="cv-view-enter flex flex-col gap-4 rounded-2xl border border-[#F5DABF]/15 bg-[#6C151E]/80 backdrop-blur-md p-5 shadow-lg shadow-black/20 sm:flex-row sm:items-center sm:justify-between">
        <div className="space-y-1.5">
          <button
            type="button"
            onClick={() => onNavigate('overview')}
            className="inline-flex items-center gap-1 text-xs font-medium text-[#E6C6BF] transition hover:text-[#FFF9F2]"
          >
            <ArrowLeft className="h-3.5 w-3.5" />
            Back to Overview
          </button>

          <div className="flex flex-wrap items-center gap-2.5">
            <h1 className="font-serif text-2xl font-semibold tracking-tight text-[#FFF9F2]">
              Verification Workspace
            </h1>
            <span className="rounded-full bg-[#F5DABF] px-2.5 py-0.5 font-mono text-xs font-semibold text-[#4A0D15]">
              {selectedModule}
            </span>
            {run ? (
              <span className="rounded-full border border-emerald-400/35 bg-[#0F3D3A] px-2.5 py-0.5 font-mono text-xs font-medium text-emerald-200">
                run: {run.run_id} · {run.status}
              </span>
            ) : (
              <span className="rounded-full border border-[#F5DABF]/25 bg-[#4A0D14] px-2.5 py-0.5 font-mono text-xs text-[#DFBDBA]">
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
              className="group inline-flex items-center gap-1.5 rounded-lg bg-[#F5DABF] px-3.5 py-2 text-xs font-semibold text-[#4A0D14] transition-all duration-200 hover:scale-[1.02] hover:shadow-[0_0_25px_rgba(245,218,191,0.3)] active:scale-[0.98]"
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
          className="flex flex-col gap-4 rounded-2xl border border-[#F5DABF]/15 bg-[#560F16]/80 backdrop-blur-md p-5 shadow-lg shadow-black/15"
        >
        <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
          <div className="space-y-1">
            <h2 className="text-sm font-semibold text-[#FFF9F2]">Run Verification Pipeline</h2>
            <p className="text-xs text-[#DFBDBA]">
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
              className="inline-flex items-center gap-2 rounded-lg bg-[#F5DABF] px-4 py-2 text-xs font-semibold text-[#4A0D14] shadow-sm transition-all duration-200 hover:scale-[1.02] hover:shadow-[0_0_25px_rgba(245,218,191,0.3)] active:scale-[0.98] disabled:cursor-not-allowed disabled:opacity-50"
            >
              <Play className="h-3.5 w-3.5" />
              {isExecuting ? 'Executing…' : `Create & Execute ${selectedModule}`}
            </button>
          </div>
        </div>

        {/* Progressive disclosure toggle */}
        <div className="border-t border-[#F5DABF]/15 pt-3">
          <button
            type="button"
            aria-expanded={advancedOpen}
            onClick={() => setAdvancedOpen((prev) => !prev)}
            className="inline-flex items-center gap-2 rounded-lg border border-[#F5DABF]/25 bg-[#560F16] px-3 py-1.5 text-xs font-medium text-[#FFF9F2] transition hover:bg-[#5E161E]"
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
              ? `Module ${run.module} · ${rules.length} extracted rules · ${changes.length} ChangeUnits. Open Evidence & Audit to inspect diffs and review changes.`
              : `Bundled read-only ${activeSample.filename} (${activeSample.source.split(/\r?\n/).length} lines) loaded. Click Create & Execute ${selectedModule} to run.`
          }
          badgeText={run ? `status: ${run.status}` : 'Ready'}
        />
      )}

      {/* B. Three-stage Verification Progress */}
      <ScrollReveal direction="up" delayMs={80}>
        <section aria-label="Verification Progress" className="flex flex-col gap-3">
        <div className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
          <div className="flex items-center gap-2 text-sm font-semibold text-[#FFF9F2]">
            <Layers className="h-4 w-4 text-[#F5DABF]" />
            <span>Verification Stages (1. Understand · 2. Verify · 3. Review)</span>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <button
              type="button"
              onClick={() => onSelectStage(Math.max(1, currentStage - 1))}
              disabled={currentStage === 1}
              className="inline-flex items-center gap-1 rounded-lg border border-[#F5DABF]/25 bg-[#560F16] px-2.5 py-1 text-xs font-medium text-[#FFF9F2] transition hover:bg-[#6A1923] disabled:cursor-not-allowed disabled:opacity-40"
            >
              <ArrowLeft className="h-3.5 w-3.5" />
              Prev
            </button>
            <button
              type="button"
              onClick={() => onSelectStage(Math.min(EVIDENCE_STAGES.length, currentStage + 1))}
              disabled={currentStage === EVIDENCE_STAGES.length}
              className="inline-flex items-center gap-1 rounded-lg border border-[#F5DABF]/25 bg-[#560F16] px-2.5 py-1 text-xs font-medium text-[#FFF9F2] transition hover:bg-[#6A1923] disabled:cursor-not-allowed disabled:opacity-40"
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

        <div className="flex flex-col gap-3 rounded-xl border border-[#F5DABF]/15 bg-[#560F16]/80 backdrop-blur-md p-4 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <p className="text-xs font-semibold uppercase tracking-wider text-[#F5DABF]">
              Selected Stage {activeStageMeta.step}: {activeStageMeta.title}
            </p>
            <p className="mt-0.5 text-xs text-[#DFBDBA]">{activeStageMeta.description}</p>
          </div>

          <button
            type="button"
            onClick={() => onOpenEvidenceStage(currentStage)}
            className="inline-flex w-fit shrink-0 items-center gap-1.5 rounded-lg border border-[#F5DABF]/30 bg-[#560F16] px-3.5 py-2 text-xs font-medium text-[#F5DABF] transition hover:bg-[#6C151E]"
          >
            Open Stage {activeStageMeta.step} in Evidence &amp; Audit
            <ArrowRight className="h-3.5 w-3.5" />
          </button>
        </div>
        </section>
      </ScrollReveal>

      {/* C. Source Explorer */}
      <ScrollReveal direction="up" delayMs={140}>
        <section
          ref={sourceViewerRef}
          aria-label="Source Explorer"
          className="flex flex-col gap-3 rounded-2xl border border-[#F5DABF]/15 bg-[#560F16]/80 backdrop-blur-md p-5 shadow-lg shadow-black/15"
        >
        <div className="flex flex-col gap-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex flex-wrap items-center gap-2">
              <Code2 className="h-4 w-4 text-[#F5DABF]" />
              <h2 className="text-sm font-semibold text-[#FFF9F2]">Source Explorer</h2>
              <span className="font-mono text-xs font-medium text-[#F5DABF]">
                {displayedFilename}
              </span>
              <span className="rounded border border-[#F5DABF]/20 bg-[#3D0910] px-2 py-0.5 font-mono text-[11px] text-[#DFBDBA]">
                {displayedLineCount} lines
              </span>
              <span className="rounded-full border border-emerald-400/30 bg-[#0F3D3A] px-2.5 py-0.5 text-[11px] font-medium text-emerald-200">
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
                  className="rounded-lg border border-[#F5DABF]/25 bg-[#560F16] px-2.5 py-1 text-[11px] font-medium text-[#FFF9F2] hover:bg-[#6C151E]"
                >
                  Clear Highlight
                </button>
              </div>
            )}
          </div>

          <div className="grid grid-cols-1 gap-3 rounded-xl border border-[#F5DABF]/15 bg-[#3D0910] p-3 md:grid-cols-3">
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
                      ? 'border-[#F5DABF] bg-[#F5DABF] font-semibold text-[#4A0D15]'
                      : 'border-[#F5DABF]/20 bg-[#560F16] text-[#E6C6BF] hover:bg-[#6C151E]'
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
                          ? 'border-[#F5DABF] bg-[#F5DABF] font-semibold text-[#4A0D15]'
                          : 'border-[#F5DABF]/20 bg-[#560F16] text-[#E6C6BF] hover:bg-[#6C151E]'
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
                            ? 'border-[#F5DABF] bg-[#F5DABF] font-semibold text-[#4A0D15]'
                            : 'border-[#F5DABF]/20 bg-[#560F16] text-[#E6C6BF] hover:bg-[#6C151E]'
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
      </ScrollReveal>
    </div>
  );
}

export default VerificationWorkspaceView;
