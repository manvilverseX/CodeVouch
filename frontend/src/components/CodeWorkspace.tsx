'use client';

import { useMemo, useState } from 'react';
import {
  ArrowLeft,
  ArrowRight,
  CheckCircle2,
  Code2,
  Eraser,
  Layers,
  RotateCcw,
} from 'lucide-react';
import CodeEditor from '@/components/CodeEditor';
import SampleSelector, { type SampleSelectionKind } from '@/components/SampleSelector';
import StageStepper from '@/components/StageStepper';
import {
  EmptyState,
  InvalidInputState,
  LoadingState,
  ReadyState,
} from '@/components/WorkspaceStates';
import {
  EVIDENCE_STAGES,
  MOCK_COBOL_SAMPLES,
  MOCK_INVALID_INPUT_C9_ENVELOPE,
} from '@/data/mock-samples';

type UiStateMode = 'ready' | 'loading' | 'empty' | 'invalid';

/**
 * Interactive Phase 1 frontend workspace combining the 3-Stage Evidence Chain
 * stepper, COBOL sample/upload selector, Monaco CodeEditor, and reusable UI states.
 *
 * Uses local mock state only; backend API integration is intentionally deferred.
 */
export function CodeWorkspace() {
  const [currentStage, setCurrentStage] = useState<number>(1);
  const [completedStages, setCompletedStages] = useState<number[]>([]);

  const [selectedSampleId, setSelectedSampleId] = useState<SampleSelectionKind>('VALENGN');
  const [selectedFilename, setSelectedFilename] = useState<string | null>(
    MOCK_COBOL_SAMPLES.VALENGN.filename,
  );
  const [sourceKind, setSourceKind] = useState<'mock' | 'upload' | null>('mock');
  const [cobolSource, setCobolSource] = useState<string>(MOCK_COBOL_SAMPLES.VALENGN.source);

  const [uiState, setUiState] = useState<UiStateMode>('ready');
  const [invalidError, setInvalidError] = useState(MOCK_INVALID_INPUT_C9_ENVELOPE.error);

  const activeStage = useMemo(
    () => EVIDENCE_STAGES.find((s) => s.step === currentStage) ?? EVIDENCE_STAGES[0],
    [currentStage],
  );

  const lineCount = useMemo(
    () => (cobolSource ? cobolSource.split(/\r?\n/).length : 0),
    [cobolSource],
  );

  const activeCopybooks = useMemo(() => {
    if (selectedSampleId === 'VALENGN' || selectedSampleId === 'INTCALC') {
      return MOCK_COBOL_SAMPLES[selectedSampleId].copybooks;
    }
    return [];
  }, [selectedSampleId]);

  const handleSelectStage = (step: number) => {
    setCurrentStage(step);
    setCompletedStages((prev) => {
      const priorSteps = EVIDENCE_STAGES.filter((s) => s.step < step).map((s) => s.step);
      return Array.from(new Set([...prev, ...priorSteps])).sort((a, b) => a - b);
    });
  };

  const handleToggleCurrentComplete = () => {
    setCompletedStages((prev) =>
      prev.includes(currentStage)
        ? prev.filter((step) => step !== currentStage)
        : [...prev, currentStage].sort((a, b) => a - b),
    );
  };

  const handleSelectSample = (sampleId: 'VALENGN' | 'INTCALC') => {
    const sample = MOCK_COBOL_SAMPLES[sampleId];
    setSelectedSampleId(sampleId);
    setSelectedFilename(sample.filename);
    setSourceKind('mock');
    setCobolSource(sample.source);
    setUiState('ready');
  };

  const handleUploadFile = (filename: string, content: string) => {
    setSelectedSampleId('CUSTOM');
    setSelectedFilename(filename);
    setSourceKind('upload');
    setCobolSource(content);
    if (!content.trim()) {
      setUiState('empty');
      return;
    }
    setUiState('ready');
  };

  const handleInvalidUpload = (_filename: string, reason: string) => {
    setInvalidError({
      code: 'INVALID_COBOL_INPUT',
      message: reason,
      retryable: false,
      attempt: 1,
    });
    setUiState('invalid');
  };

  const handleClearWorkspace = () => {
    setSelectedSampleId(null);
    setSelectedFilename(null);
    setSourceKind(null);
    setCobolSource('');
    setUiState('empty');
  };

  const handleRestoreDefault = () => {
    handleSelectSample('VALENGN');
    setInvalidError(MOCK_INVALID_INPUT_C9_ENVELOPE.error);
  };

  return (
    <div className="flex flex-col gap-6">
      <section className="flex flex-col gap-3">
        <div className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
          <div className="flex items-center gap-2 text-sm font-medium text-slate-200">
            <Layers className="h-4 w-4 text-sky-400" />
            <span>3-Stage Evidence Chain</span>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <button
              type="button"
              onClick={() => handleSelectStage(Math.max(1, currentStage - 1))}
              disabled={currentStage === 1}
              className="inline-flex items-center gap-1 rounded-md border border-slate-700 bg-slate-900 px-2.5 py-1 text-xs font-medium text-slate-200 transition hover:bg-slate-800 disabled:cursor-not-allowed disabled:opacity-40"
            >
              <ArrowLeft className="h-3.5 w-3.5" />
              Prev
            </button>
            <button
              type="button"
              onClick={handleToggleCurrentComplete}
              className="inline-flex items-center gap-1 rounded-md border border-emerald-500/40 bg-emerald-500/10 px-2.5 py-1 text-xs font-medium text-emerald-300 transition hover:bg-emerald-500/20"
            >
              <CheckCircle2 className="h-3.5 w-3.5" />
              {completedStages.includes(currentStage) ? 'Marked Complete' : 'Mark Complete'}
            </button>
            <button
              type="button"
              onClick={() => handleSelectStage(Math.min(EVIDENCE_STAGES.length, currentStage + 1))}
              disabled={currentStage === EVIDENCE_STAGES.length}
              className="inline-flex items-center gap-1 rounded-md border border-slate-700 bg-slate-900 px-2.5 py-1 text-xs font-medium text-slate-200 transition hover:bg-slate-800 disabled:cursor-not-allowed disabled:opacity-40"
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
          onSelectStage={handleSelectStage}
        />
      </section>

      <SampleSelector
        selectedSampleId={selectedSampleId}
        selectedFilename={selectedFilename}
        sourceKind={sourceKind}
        onSelectSample={handleSelectSample}
        onUploadFile={handleUploadFile}
        onInvalidUpload={handleInvalidUpload}
      />

      <section
        aria-label="UI State Preview Controls"
        className="flex flex-col gap-3 rounded-xl border border-slate-800 bg-slate-900/40 p-4 sm:flex-row sm:items-center sm:justify-between"
      >
        <div>
          <h2 className="text-xs font-semibold uppercase tracking-wider text-slate-300">
            Workspace State Preview
          </h2>
          <p className="text-xs text-slate-400">
            Inspect reusable UI states using local mock state (no API calls wired yet).
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {(
            [
              { id: 'ready', label: 'Ready' },
              { id: 'loading', label: 'Loading' },
              { id: 'empty', label: 'Empty' },
              { id: 'invalid', label: 'Invalid Input (400)' },
            ] as const
          ).map((mode) => {
            const active = uiState === mode.id;
            return (
              <button
                key={mode.id}
                type="button"
                onClick={() => {
                  if (mode.id === 'invalid') {
                    setInvalidError(MOCK_INVALID_INPUT_C9_ENVELOPE.error);
                  }
                  if (mode.id === 'ready' && !cobolSource.trim()) {
                    handleSelectSample('VALENGN');
                    return;
                  }
                  setUiState(mode.id);
                }}
                aria-pressed={active}
                className={`rounded-md border px-2.5 py-1 text-xs font-medium transition ${
                  active
                    ? mode.id === 'invalid'
                      ? 'border-rose-500/60 bg-rose-500/15 text-rose-200'
                      : 'border-sky-500/60 bg-sky-500/15 text-sky-200'
                    : 'border-slate-700 bg-slate-950 text-slate-300 hover:border-slate-600 hover:text-white'
                }`}
              >
                {mode.label}
              </button>
            );
          })}
        </div>
      </section>

      {uiState === 'loading' && <LoadingState />}

      {uiState === 'empty' && (
        <EmptyState
          action={
            <>
              <button
                type="button"
                onClick={() => handleSelectSample('VALENGN')}
                className="rounded-md border border-sky-500/50 bg-sky-500/15 px-3 py-1.5 text-xs font-medium text-sky-200 transition hover:bg-sky-500/25"
              >
                Load VALENGN.cbl
              </button>
              <button
                type="button"
                onClick={() => handleSelectSample('INTCALC')}
                className="rounded-md border border-slate-700 bg-slate-900 px-3 py-1.5 text-xs font-medium text-slate-200 transition hover:bg-slate-800"
              >
                Load INTCALC.cbl
              </button>
            </>
          }
        />
      )}

      {uiState === 'invalid' && (
        <InvalidInputState
          code={invalidError.code}
          message={invalidError.message}
          retryable={invalidError.retryable}
          attempt={invalidError.attempt}
          onReset={handleRestoreDefault}
        />
      )}

      {uiState === 'ready' && (
        <section className="flex flex-col gap-4">
          <ReadyState
            title={`Ready — ${selectedFilename ?? 'COBOL Source'}`}
            description={`Stage ${activeStage.step} (${activeStage.title}) preview active with local mock state.`}
          />

          <div className="grid grid-cols-1 gap-4 lg:grid-cols-12">
            <div className="flex flex-col gap-3 lg:col-span-8">
              <div className="flex flex-col gap-2 rounded-xl border border-slate-800 bg-slate-900/60 px-4 py-3 sm:flex-row sm:items-center sm:justify-between">
                <div className="flex flex-wrap items-center gap-2 text-sm font-medium text-slate-200">
                  <Code2 className="h-4 w-4 text-sky-400" />
                  <span className="font-mono">{selectedFilename ?? 'Untitled.cbl'}</span>
                  <span className="rounded border border-slate-700 bg-slate-950 px-2 py-0.5 text-[11px] font-mono text-slate-400">
                    {lineCount} lines
                  </span>
                  <span className="rounded border border-amber-500/30 bg-amber-500/10 px-2 py-0.5 text-[11px] text-amber-300">
                    {sourceKind === 'upload' ? 'Uploaded File' : 'Mock Content'}
                  </span>
                </div>

                <div className="flex items-center gap-2">
                  {selectedSampleId && selectedSampleId !== 'CUSTOM' && (
                    <button
                      type="button"
                      onClick={() => handleSelectSample(selectedSampleId)}
                      className="inline-flex items-center gap-1 rounded border border-slate-700 bg-slate-950 px-2 py-1 text-xs text-slate-300 transition hover:border-slate-600 hover:text-white"
                    >
                      <RotateCcw className="h-3 w-3" />
                      Reset
                    </button>
                  )}
                  <button
                    type="button"
                    onClick={handleClearWorkspace}
                    className="inline-flex items-center gap-1 rounded border border-slate-700 bg-slate-950 px-2 py-1 text-xs text-slate-300 transition hover:border-slate-600 hover:text-white"
                  >
                    <Eraser className="h-3 w-3" />
                    Clear
                  </button>
                </div>
              </div>

              <CodeEditor
                value={cobolSource}
                language="plaintext"
                theme="vs-dark"
                height="420px"
                onChange={(nextValue) => {
                  const updated = nextValue ?? '';
                  setCobolSource(updated);
                }}
              />
            </div>

            <aside className="flex flex-col gap-3 rounded-xl border border-slate-800 bg-slate-900/60 p-4 lg:col-span-4">
              <div className="flex items-center justify-between border-b border-slate-800 pb-3">
                <div>
                  <span className="font-mono text-[11px] uppercase tracking-wider text-sky-400">
                    Stage {activeStage.step} of {EVIDENCE_STAGES.length}
                  </span>
                  <h3 className="text-base font-semibold text-slate-100">{activeStage.title}</h3>
                </div>
                <span className="rounded-full border border-slate-700 bg-slate-950 px-2.5 py-0.5 text-[11px] font-mono text-slate-300">
                  Demo Mode
                </span>
              </div>

              <p className="text-xs leading-relaxed text-slate-300">{activeStage.description}</p>

              <div className="rounded-lg border border-slate-800 bg-slate-950 p-3">
                <div className="text-[11px] font-mono uppercase tracking-wider text-slate-400">
                  Local Mock Output Preview
                </div>
                <p className="mt-1.5 text-xs text-slate-300">{activeStage.mockDeliverable}</p>
              </div>

              <div className="rounded-lg border border-slate-800 bg-slate-950 p-3">
                <div className="text-[11px] font-mono uppercase tracking-wider text-slate-400">
                  Active Source Context
                </div>
                <dl className="mt-2 space-y-1.5 text-xs">
                  <div className="flex items-center justify-between gap-2">
                    <dt className="text-slate-400">Filename</dt>
                    <dd className="font-mono text-slate-200">{selectedFilename ?? 'None'}</dd>
                  </div>
                  <div className="flex items-center justify-between gap-2">
                    <dt className="text-slate-400">Origin</dt>
                    <dd className="text-slate-200">
                      {sourceKind === 'upload' ? 'Browser Upload' : 'Local Mock Fixture'}
                    </dd>
                  </div>
                  <div className="flex items-center justify-between gap-2">
                    <dt className="text-slate-400">Copybooks</dt>
                    <dd className="font-mono text-slate-200">
                      {activeCopybooks.length > 0 ? activeCopybooks.join(', ') : 'None listed'}
                    </dd>
                  </div>
                </dl>
              </div>

              <div className="mt-auto rounded-lg border border-slate-800 bg-slate-950/70 p-3 text-[11px] text-slate-400">
                Backend integration pending: run creation, stage execution, and generated OpenAPI
                types will replace this mock panel once the backend is running.
              </div>
            </aside>
          </div>
        </section>
      )}
    </div>
  );
}

export default CodeWorkspace;
