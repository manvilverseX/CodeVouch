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
import { FeatureStatusBadge, FeatureStatusNote } from '@/components/FeatureStatusBadge';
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
import { FEATURE_STATUS } from '@/data/feature-status';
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
import { plural } from '@/lib/format';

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
  generateStage2Inputs: boolean;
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
  onToggleGenerateStage2Inputs: (next: boolean) => void;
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
 * View 2 — Verification Workspace: run header, execution CTA, collapsible Advanced Settings,
 * 3-stage verification progress, and organised COBOL/Copybook/Java Source Explorer.
 */
export function VerificationWorkspaceView({
  selectedModule,
  selectedBaseline,
  enableRepair,
  compareLegacy,
  generateStage2Inputs,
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
  onToggleGenerateStage2Inputs,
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
      <section className="cv-view-enter flex flex-col gap-4 rounded-2xl border border-bone/15 bg-raised/80 backdrop-blur-md p-5 shadow-lg shadow-black/20 sm:flex-row sm:items-center sm:justify-between">
        <div className="space-y-1.5">
          <button
            type="button"
            onClick={() => onNavigate('overview')}
            className="inline-flex items-center gap-1 text-xs font-medium text-sand transition hover:text-bone"
          >
            <ArrowLeft className="h-3.5 w-3.5" />
            Back to Overview
          </button>

          <div className="flex flex-wrap items-center gap-2.5">
            <h1 className="font-display text-3xl font-bold uppercase tracking-wide text-bone">
              Verification Workspace
            </h1>
            <span className="rounded-sm bg-bone px-2.5 py-0.5 font-mono text-xs font-semibold text-void">
              {selectedModule}
            </span>
            {run ? (
              <span className="rounded-sm border border-emerald-400/35 bg-ok-bg px-2.5 py-0.5 font-mono text-xs font-medium text-emerald-200">
                run {run.run_id.slice(0, 8)} · {run.status}
              </span>
            ) : (
              <span className="rounded-sm border border-bone/25 bg-well px-2.5 py-0.5 font-mono text-xs text-sand">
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
              className="group inline-flex items-center gap-1.5 rounded-lg bg-bone px-3.5 py-2 text-xs font-semibold text-void transition-all duration-200"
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
          className="flex flex-col gap-4 rounded-2xl border border-bone/15 bg-panel/80 backdrop-blur-md p-5 shadow-lg shadow-black/15"
        >
        <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
          <div className="space-y-1">
            <h2 className="text-base font-semibold text-bone">Run verification pipeline</h2>
            <p className="max-w-2xl text-sm text-sand">
              Creates a saved run and executes all three stages for{' '}
              <span className="font-mono font-semibold text-bone">{selectedModule}</span>. This calls
              Gemini and both sandboxes, and usually takes a minute or more.
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2.5">
            {run && (
              <button
                type="button"
                disabled={isExecuting}
                onClick={onResetRun}
                className="inline-flex items-center gap-1.5 rounded-lg border border-bone/25 bg-panel px-3.5 py-2 text-xs font-medium text-bone transition hover:bg-raised disabled:opacity-50"
              >
                <RotateCcw className="h-3.5 w-3.5" />
                Reset Run
              </button>
            )}

            <button
              type="button"
              disabled={isExecuting}
              onClick={onRunPipeline}
              className="inline-flex min-h-11 items-center gap-2 rounded-lg bg-phosphor px-5 py-2 text-sm font-semibold text-void transition-colors hover:bg-white disabled:cursor-not-allowed disabled:opacity-50"
            >
              <Play className="h-3.5 w-3.5" />
              {isExecuting ? 'Executing…' : `Run ${selectedModule}`}
            </button>
          </div>
        </div>

        <label
          className={`flex items-start gap-3 rounded-lg border p-4 transition-colors ${
            compareLegacy && !isExecuting ? 'cursor-pointer hover:border-bone/40' : 'cursor-not-allowed'
          } ${
            generateStage2Inputs && compareLegacy
              ? 'border-phosphor/45 bg-phosphor/5'
              : 'border-bone/20 bg-well'
          }`}
        >
          <input
            type="checkbox"
            checked={generateStage2Inputs && compareLegacy}
            disabled={isExecuting || !compareLegacy}
            onChange={(e) => onToggleGenerateStage2Inputs(e.target.checked)}
            className="mt-0.5 h-4 w-4 shrink-0 accent-phosphor"
          />
          <span className="min-w-0 space-y-1.5">
            <span className="flex flex-wrap items-center gap-2">
              <span className="text-sm font-semibold text-bone">Generate extra Stage 2 inputs</span>
              <FeatureStatusBadge feature="generatedStage2Inputs" />
            </span>
            <span className="block text-xs leading-relaxed text-sand">
              {compareLegacy
                ? FEATURE_STATUS.generatedStage2Inputs.note
                : 'Unavailable while the COBOL comparison is off, because Stage 2 does not run.'}{' '}
              After a run, Evidence &amp; Audit shows how many generated inputs were actually used.
            </span>
          </span>
        </label>

        {selectedModule === 'INTCALC' && <FeatureStatusNote feature="intcalcParity" />}

        {/* Progressive disclosure toggle */}
        <div className="border-t border-bone/15 pt-3">
          <button
            type="button"
            aria-expanded={advancedOpen}
            onClick={() => setAdvancedOpen((prev) => !prev)}
            className="inline-flex items-center gap-2 rounded-lg border border-bone/25 bg-panel px-3 py-1.5 text-xs font-medium text-bone transition hover:bg-raised"
          >
            <SlidersHorizontal className="h-3.5 w-3.5 text-phosphor" />
            <span>Advanced settings and fault injection</span>
            <span className="hidden text-[11px] text-ash sm:inline">
              COBOL comparison {compareLegacy ? 'on' : 'off'}, repair {enableRepair ? 'on' : 'off'}
              {selectedFaultMode ? `, fault ${selectedFaultMode}` : ''}
            </span>
            {advancedOpen ? (
              <ChevronUp className="h-3.5 w-3.5 text-ash" />
            ) : (
              <ChevronDown className="h-3.5 w-3.5 text-ash" />
            )}
          </button>

          {(advancedOpen || retryableBannerPayload !== null) && (
            <div className="mt-3 space-y-4 rounded-xl border border-bone/15 bg-well p-4">
              {advancedOpen && (
                <div className="flex flex-col gap-4">
                <div className="flex flex-wrap items-center gap-3">
                  <div className="flex items-center gap-2 rounded-lg border border-bone/25 bg-well px-3 py-1.5">
                    <label
                      htmlFor="baseline-arm-select"
                      className="text-xs font-medium text-sand"
                    >
                      Arm label
                    </label>
                    <select
                      id="baseline-arm-select"
                      aria-label="Arm label stored with the run"
                      disabled={isExecuting}
                      value={selectedBaseline}
                      onChange={(e) =>
                        onSelectBaseline(e.target.value as RunResponse['baseline'])
                      }
                      className="bg-transparent font-mono text-xs font-semibold text-bone focus:outline-none disabled:opacity-50"
                    >
                      <option className="bg-well" value="B2">
                        B2 (CodeVouch evidence chain)
                      </option>
                      <option className="bg-well" value="B1">
                        B1 (compiler retry)
                      </option>
                      <option className="bg-well" value="B0">
                        B0 (one-shot)
                      </option>
                    </select>
                  </div>

                  <label className="inline-flex cursor-pointer items-center gap-2 rounded-lg border border-bone/25 bg-well px-3 py-1.5 text-xs text-bone">
                    <input
                      type="checkbox"
                      checked={compareLegacy}
                      disabled={isExecuting}
                      onChange={(e) => onToggleCompareLegacy(e.target.checked)}
                      className="h-3.5 w-3.5 accent-phosphor"
                    />
                    <span>Compare with COBOL</span>
                  </label>

                  <label className="inline-flex cursor-pointer items-center gap-2 rounded-lg border border-bone/25 bg-well px-3 py-1.5 text-xs text-bone">
                    <input
                      type="checkbox"
                      checked={enableRepair}
                      disabled={isExecuting}
                      onChange={(e) => onToggleEnableRepair(e.target.checked)}
                      className="h-3.5 w-3.5 accent-phosphor"
                    />
                    <span>Allow bounded repair</span>
                  </label>
                </div>
                <FeatureStatusNote feature="liveBaselineArm" />
                <FeatureStatusNote feature="vertexAi" />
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
          description="Stage 1 extracts rules, Stage 2 checks them against COBOL, and Stage 3 translates to Java and compares."
        />
      ) : (
        <ReadyState
          title={
            run
              ? `Run ${run.run_id}`
              : `${activeSample.filename} is ready`
          }
          description={
            run
              ? `${run.module}: ${plural(rules.length, 'extracted rule')}, ${plural(changes.length, 'change')}. Open Evidence & Audit to inspect differences and review each change.`
              : `Read-only source, ${plural(activeSample.source.split(/\r?\n/).length, 'line')}. Nothing has been run in this session yet.`
          }
          badgeText={run ? run.status : 'Ready'}
          tone={run && run.status !== 'completed' ? 'attention' : 'ok'}
        />
      )}

      {/* B. Three-stage Verification Progress */}
      <ScrollReveal direction="up" delayMs={80}>
        <section aria-label="Verification Progress" className="flex flex-col gap-3">
        <div className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
          <div className="flex items-center gap-2 text-sm font-semibold text-bone">
            <Layers className="h-4 w-4 text-phosphor" />
            <span>Verification stages</span>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <button
              type="button"
              onClick={() => onSelectStage(Math.max(1, currentStage - 1))}
              disabled={currentStage === 1}
              className="inline-flex items-center gap-1 rounded-lg border border-bone/25 bg-panel px-2.5 py-1 text-xs font-medium text-bone transition hover:bg-raised disabled:cursor-not-allowed disabled:opacity-40"
            >
              <ArrowLeft className="h-3.5 w-3.5" />
              Prev
            </button>
            <button
              type="button"
              onClick={() => onSelectStage(Math.min(EVIDENCE_STAGES.length, currentStage + 1))}
              disabled={currentStage === EVIDENCE_STAGES.length}
              className="inline-flex items-center gap-1 rounded-lg border border-bone/25 bg-panel px-2.5 py-1 text-xs font-medium text-bone transition hover:bg-raised disabled:cursor-not-allowed disabled:opacity-40"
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

        <div className="flex flex-col gap-3 rounded-xl border border-bone/15 bg-panel/80 backdrop-blur-md p-4 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <p className="text-sm font-semibold text-phosphor">
              Stage {activeStageMeta.step}: {activeStageMeta.title}
            </p>
            <p className="mt-0.5 text-xs text-sand">{activeStageMeta.description}</p>
          </div>

          <button
            type="button"
            onClick={() => onOpenEvidenceStage(currentStage)}
            className="inline-flex w-fit shrink-0 items-center gap-1.5 rounded-lg border border-bone/30 bg-panel px-3.5 py-2 text-xs font-medium text-phosphor transition hover:bg-raised"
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
          className="flex flex-col gap-3 rounded-2xl border border-bone/15 bg-panel/80 backdrop-blur-md p-5 shadow-lg shadow-black/15"
        >
        <div className="flex flex-col gap-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex flex-wrap items-center gap-2">
              <Code2 className="h-4 w-4 text-phosphor" />
              <h2 className="text-sm font-semibold text-bone">Source Explorer</h2>
              <span className="font-mono text-xs font-medium text-phosphor">
                {displayedFilename}
              </span>
              <span className="rounded border border-bone/20 bg-well px-2 py-0.5 font-mono text-[11px] text-sand">
                {displayedLineCount} lines
              </span>
              <span className="rounded-sm border border-emerald-400/30 bg-ok-bg px-2.5 py-0.5 text-[11px] font-medium text-emerald-200">
                {activeJavaChange
                  ? `Generated Java (${activeJavaChange.change_id})`
                  : resolvedCobolSource.isCopybook
                    ? 'Copybook (Read-Only)'
                    : 'COBOL Program (Read-Only)'}
              </span>
            </div>

            {highlightedTarget && (
              <div className="flex items-center gap-2">
                <span className="inline-flex items-center gap-1 rounded-sm border border-bone/35 bg-well px-2.5 py-0.5 font-mono text-[11px] font-medium text-phosphor">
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
                  className="rounded-lg border border-bone/25 bg-panel px-2.5 py-1 text-[11px] font-medium text-bone hover:bg-raised"
                >
                  Clear Highlight
                </button>
              </div>
            )}
          </div>

          <div className="grid grid-cols-1 gap-3 rounded-xl border border-bone/15 bg-well p-3 md:grid-cols-3">
            <div className="space-y-1.5">
              <div className="font-mono text-[10px] font-semibold uppercase tracking-wider text-ash">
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
                      ? 'border-bone bg-bone font-semibold text-void'
                      : 'border-bone/20 bg-panel text-sand hover:bg-raised'
                  }`}
                >
                  {activeSample.filename}
                </button>
              </div>
            </div>

            <div className="space-y-1.5">
              <div className="font-mono text-[10px] font-semibold uppercase tracking-wider text-ash">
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
                          ? 'border-bone bg-bone font-semibold text-void'
                          : 'border-bone/20 bg-panel text-sand hover:bg-raised'
                      }`}
                    >
                      {copybook}
                    </button>
                  );
                })}
              </div>
            </div>

            <div className="space-y-1.5">
              <div className="font-mono text-[10px] font-semibold uppercase tracking-wider text-ash">
                Java Translation ({javaChanges.length})
              </div>
              {javaChanges.length === 0 ? (
                <p className="text-xs text-ash">Available after run execution.</p>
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
                            ? 'border-bone bg-bone font-semibold text-void'
                            : 'border-bone/20 bg-panel text-sand hover:bg-raised'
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
            <p className="rounded-lg border border-amber-300/35 bg-warn-bg/70 px-3 py-2 text-xs text-amber-200">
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
