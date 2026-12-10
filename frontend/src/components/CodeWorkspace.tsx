'use client';

import { useCallback, useMemo, useRef, useState } from 'react';
import {
  ArrowLeft,
  ArrowRight,
  BarChart3,
  Code2,
  Layers,
  LocateFixed,
  Play,
  RotateCcw,
} from 'lucide-react';
import BaselineShowdownPanel from '@/components/BaselineShowdownPanel';
import CodeEditor from '@/components/CodeEditor';
import FaultRecoveryPanel from '@/components/FaultRecoveryPanel';
import type { SourceJumpTarget } from '@/components/RiskCard';
import SampleSelector from '@/components/SampleSelector';
import {
  Stage1RulesPanel,
  Stage2ParityPanel,
  Stage3TranslationPanel,
  summarizeParityResults,
  type PerChangeReviewUiState,
} from '@/components/StagePanels';
import StageStepper from '@/components/StageStepper';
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
import {
  ApiClientError,
  createRun,
  executeRun,
  getRunAudit,
  listRunChanges,
  listRuns,
  probeFaultRecovery,
  reviewChange,
} from '@/lib/api-client';
import type {
  AuditTrailResponse,
  ChangeReviewRequest,
  ChangeUnit,
  ExtractedRule,
  FaultMode,
  ParityResult,
  RunResponse,
} from '@/lib/api-types';

interface WorkspaceErrorState {
  source: 'run' | 'changes' | 'review' | 'audit' | 'probe';
  status?: number;
  code: string;
  message: string;
  retryable: boolean;
  attempt: number;
  rawDetail?: unknown;
}

function toWorkspaceError(
  source: WorkspaceErrorState['source'],
  err: unknown,
): WorkspaceErrorState {
  if (err instanceof ApiClientError) {
    return {
      source,
      status: err.status,
      code: err.code,
      message: err.message,
      retryable: err.retryable,
      attempt: err.attempt,
      rawDetail: err.envelope ?? err.validationDetail,
    };
  }
  if (err instanceof Error) {
    return {
      source,
      status: 0,
      code: 'NETWORK_ERROR',
      message: err.message,
      retryable: true,
      attempt: 1,
    };
  }
  return {
    source,
    status: 0,
    code: 'UNKNOWN_ERROR',
    message: 'An unexpected error occurred while contacting the backend.',
    retryable: false,
    attempt: 1,
  };
}

/**
 * Phase 3 CodeVouch workspace connecting module selection (`VALENGN`, `INTCALC`),
 * live execution (`createRun` -> `executeRun`), Risk Cards, clickable `file:line`
 * Monaco highlights (`.cbl` & `.cpy`), C12 `X-CodeVouch-Fault` recovery UI, and
 * independent per-change review with audit verification.
 */
export function CodeWorkspace() {
  const [workspaceTab, setWorkspaceTab] = useState<'evidence' | 'showdown'>('evidence');
  const [selectedModule, setSelectedModule] = useState<SampleModuleId>('VALENGN');
  const [selectedBaseline, setSelectedBaseline] = useState<RunResponse['baseline']>('B2');
  const [enableRepair, setEnableRepair] = useState<boolean>(false);
  const [compareLegacy, setCompareLegacy] = useState<boolean>(true);
  const [selectedFaultMode, setSelectedFaultMode] = useState<FaultMode | null>(null);
  const [currentStage, setCurrentStage] = useState<number>(1);

  const [run, setRun] = useState<RunResponse | null>(null);
  const [liveRuns, setLiveRuns] = useState<RunResponse[]>([]);
  const [isLoadingRuns, setIsLoadingRuns] = useState<boolean>(false);
  const [runsError, setRunsError] = useState<WorkspaceErrorState | null>(null);
  const [hasLoadedRuns, setHasLoadedRuns] = useState<boolean>(false);
  const [rules, setRules] = useState<ExtractedRule[]>([]);
  const [changes, setChanges] = useState<ChangeUnit[]>([]);
  const [audit, setAudit] = useState<AuditTrailResponse | null>(null);
  const [auditPending, setAuditPending] = useState<boolean>(false);

  const [isExecuting, setIsExecuting] = useState<boolean>(false);
  const [executionPhaseLabel, setExecutionPhaseLabel] = useState<string>('');
  const [isRefreshing, setIsRefreshing] = useState<boolean>(false);
  const [isProbing, setIsProbing] = useState<boolean>(false);
  const [probeResult, setProbeResult] = useState<unknown>(null);
  const [reviewStates, setReviewStates] = useState<Record<string, PerChangeReviewUiState>>({});
  const [errorState, setErrorState] = useState<WorkspaceErrorState | null>(null);

  const [activeSourceFile, setActiveSourceFile] = useState<string>(
    BUNDLED_COBOL_SAMPLES.VALENGN.filename,
  );
  const [highlightedTarget, setHighlightedTarget] = useState<SourceJumpTarget | null>(null);
  const [sourceJumpNotice, setSourceJumpNotice] = useState<string | null>(null);

  const inFlightRef = useRef<boolean>(false);
  const reviewInFlightIdsRef = useRef<Set<string>>(new Set());
  const sourceViewerRef = useRef<HTMLElement | null>(null);

  const activeSample = BUNDLED_COBOL_SAMPLES[selectedModule];
  const showdownRuns = useMemo<RunResponse[]>(() => {
    if (!run) {
      return liveRuns;
    }
    const idx = liveRuns.findIndex((item) => item.run_id === run.run_id);
    if (idx === -1) {
      return [run, ...liveRuns];
    }
    const copy = [...liveRuns];
    copy[idx] = run;
    return copy;
  }, [liveRuns, run]);
  const availableSourceFiles = useMemo(
    () => [activeSample.filename, ...activeSample.copybooks],
    [activeSample.filename, activeSample.copybooks],
  );

  const resolvedSource = useMemo(
    () =>
      resolveBundledSource(activeSourceFile) ?? {
        filename: activeSample.filename,
        subtitle: activeSample.subtitle,
        source: activeSample.source,
        isCopybook: false,
      },
    [activeSourceFile, activeSample],
  );

  const lineCount = useMemo(
    () => resolvedSource.source.split(/\r?\n/).length,
    [resolvedSource.source],
  );

  const parityResults = useMemo<ParityResult[]>(() => {
    const changeParity = changes.flatMap((change) => change.parity_results ?? []);
    if (changeParity.length > 0) {
      return changeParity;
    }
    return run?.parity_results ?? [];
  }, [changes, run?.parity_results]);

  const paritySummary = useMemo(
    () => summarizeParityResults(run, parityResults, compareLegacy),
    [run, parityResults, compareLegacy],
  );

  const completedStages = useMemo<number[]>(() => {
    if (!run) {
      return [];
    }
    const done: number[] = [];
    if (rules.length > 0) {
      done.push(1);
    }
    if (paritySummary.status === 'match_confirmed') {
      done.push(2);
    }
    if (changes.length > 0 && changes.some((c) => Boolean(c.java_code.trim()))) {
      done.push(3);
    }
    return done;
  }, [run, rules.length, paritySummary.status, changes]);

  const pendingStages = useMemo<number[]>(() => {
    if (!run) {
      return [];
    }
    if (
      paritySummary.status === 'unavailable' ||
      paritySummary.status === 'skipped' ||
      paritySummary.status === 'match_unconfirmed'
    ) {
      return [2];
    }
    return [];
  }, [run, paritySummary.status]);

  const errorStages = useMemo<number[]>(() => {
    if (!run) {
      return [];
    }
    if (paritySummary.status === 'mismatch' || paritySummary.status === 'error') {
      return [2];
    }
    return [];
  }, [run, paritySummary.status]);

  const stageStatusLabels = useMemo<Record<number, string>>(() => {
    if (!run) {
      return { 1: 'Not Run', 2: 'Not Run', 3: 'Not Run' };
    }
    const stage2Label = (() => {
      switch (paritySummary.status) {
        case 'unavailable':
          return 'Unavailable';
        case 'skipped':
          return `Skipped (${paritySummary.skippedCount})`;
        case 'error':
          return `Exec Error (${paritySummary.errorCount})`;
        case 'mismatch':
          return `Mismatch (${paritySummary.mismatchCount})`;
        case 'match_confirmed':
          return `Match (${paritySummary.matchCount})`;
        case 'match_unconfirmed':
          return `Match (${paritySummary.matchCount}) · Unconfirmed`;
        default:
          return 'Not Run';
      }
    })();

    return {
      1: rules.length > 0 ? `${rules.length} Rules` : 'Empty',
      2: stage2Label,
      3:
        changes.length > 0
          ? `${changes.length} ChangeUnit${changes.length === 1 ? '' : 's'}`
          : 'Empty',
    };
  }, [run, rules.length, changes.length, paritySummary]);

  const activeStage = useMemo(
    () => EVIDENCE_STAGES.find((s) => s.step === currentStage) ?? EVIDENCE_STAGES[0],
    [currentStage],
  );

  const fetchAuditSafe = useCallback(
    async (runId: string, faultOverride?: FaultMode | null) => {
      try {
        const trail = await getRunAudit(runId, undefined, {
          faultMode: faultOverride === undefined ? selectedFaultMode : faultOverride,
        });
        setAudit(trail);
        setAuditPending(false);
      } catch (err) {
        if (err instanceof ApiClientError && err.status === 404) {
          setAudit(null);
          setAuditPending(true);
          return;
        }
        setErrorState(toWorkspaceError('audit', err));
      }
    },
    [selectedFaultMode],
  );

  const resetRunState = (nextModule?: SampleModuleId) => {
    const targetSample = BUNDLED_COBOL_SAMPLES[nextModule ?? selectedModule];
    setRun(null);
    setRules([]);
    setChanges([]);
    setAudit(null);
    setAuditPending(false);
    setProbeResult(null);
    setReviewStates({});
    reviewInFlightIdsRef.current.clear();
    setErrorState(null);
    setActiveSourceFile(targetSample.filename);
    setHighlightedTarget(null);
    setSourceJumpNotice(null);
  };

  const handleSelectModule = (moduleId: SampleModuleId) => {
    if (inFlightRef.current || isExecuting) {
      return;
    }
    setSelectedModule(moduleId);
    setCurrentStage(1);
    resetRunState(moduleId);
  };

  const handleJumpToSource = useCallback(
    (target: SourceJumpTarget) => {
      const matched = resolveBundledSource(target.file);
      if (!matched) {
        setSourceJumpNotice(
          `Source file "${target.file}" is not in the bundled COBOL/copybook viewer.`,
        );
        return;
      }
      setSourceJumpNotice(null);
      setActiveSourceFile(matched.filename);
      setHighlightedTarget({ ...target, file: matched.filename });
      sourceViewerRef.current?.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
    },
    [],
  );

  const upsertLiveRun = useCallback((nextRun: RunResponse) => {
    setLiveRuns((prev) => {
      const idx = prev.findIndex((item) => item.run_id === nextRun.run_id);
      if (idx === -1) {
        return [nextRun, ...prev];
      }
      const copy = [...prev];
      copy[idx] = nextRun;
      return copy;
    });
  }, []);

  const handleRefreshRuns = useCallback(async () => {
    setIsLoadingRuns(true);
    setRunsError(null);
    try {
      const fetched = await listRuns({ faultMode: selectedFaultMode });
      setLiveRuns(fetched);
      setHasLoadedRuns(true);
    } catch (err) {
      setRunsError(toWorkspaceError('run', err));
    } finally {
      setIsLoadingRuns(false);
    }
  }, [selectedFaultMode]);

  const handleRunPipeline = useCallback(
    async (reuseRunId?: string, faultOverride?: FaultMode | null) => {
      if (inFlightRef.current) {
        return;
      }
      const effectiveFault = faultOverride === undefined ? selectedFaultMode : faultOverride;
      inFlightRef.current = true;
      setIsExecuting(true);
      setErrorState(null);
      setReviewStates({});
      reviewInFlightIdsRef.current.clear();

      try {
        let activeRunId = reuseRunId;
        if (!activeRunId) {
          setExecutionPhaseLabel(
            `Creating run for ${selectedModule} (baseline ${selectedBaseline})…`,
          );
          const created = await createRun(
            {
              module: selectedModule,
              baseline: selectedBaseline,
              fault_mode: effectiveFault,
            },
            { faultMode: effectiveFault },
          );
          activeRunId = created.run_id;
          setRun(created);
          upsertLiveRun(created);
          setRules([]);
          setChanges([]);
          setAudit(null);
          setAuditPending(true);
        }

        setExecutionPhaseLabel(
          `Executing Stages 1–3 for ${activeRunId} (enable_repair=${String(
            enableRepair,
          )}, compare_legacy=${String(compareLegacy)})…`,
        );
        const executed = await executeRun(
          activeRunId,
          {
            enable_repair: enableRepair,
            compare_legacy: compareLegacy,
          },
          { faultMode: effectiveFault },
        );

        const resolvedRules = executed.rules ?? executed.run.rules ?? [];
        const resolvedChanges = executed.changes ?? executed.run.changes ?? [];
        setRun(executed.run);
        upsertLiveRun(executed.run);
        setRules(resolvedRules);
        setChanges(resolvedChanges);

        await fetchAuditSafe(executed.run.run_id, effectiveFault);
      } catch (err) {
        if (err instanceof ApiClientError && err.code === 'RUN_NOT_FOUND') {
          setRun(null);
        }
        setErrorState(toWorkspaceError('run', err));
      } finally {
        inFlightRef.current = false;
        setIsExecuting(false);
        setExecutionPhaseLabel('');
      }
    },
    [
      selectedModule,
      selectedBaseline,
      selectedFaultMode,
      enableRepair,
      compareLegacy,
      fetchAuditSafe,
      upsertLiveRun,
    ],
  );

  const handleRunFaultProbe = useCallback(
    async (faultOverride?: FaultMode | null) => {
      if (isProbing || isExecuting) {
        return;
      }
      const effectiveFault = faultOverride === undefined ? selectedFaultMode : faultOverride;
      const probeRunId =
        run?.run_id ??
        (typeof crypto !== 'undefined' && typeof crypto.randomUUID === 'function'
          ? `probe-${crypto.randomUUID()}`
          : `probe-${Date.now()}`);

      setIsProbing(true);
      setErrorState(null);
      try {
        const result = await probeFaultRecovery(probeRunId, { faultMode: effectiveFault });
        setProbeResult(result);
      } catch (err) {
        setErrorState(toWorkspaceError('probe', err));
      } finally {
        setIsProbing(false);
      }
    },
    [isProbing, isExecuting, selectedFaultMode, run?.run_id],
  );

  const refreshChangesForRun = useCallback(
    async (runId: string) => {
      setIsRefreshing(true);
      try {
        const response = await listRunChanges(runId, { faultMode: selectedFaultMode });
        const nextChanges = response.changes ?? [];
        setChanges(nextChanges);
        setRun((prev) => {
          if (!prev || prev.run_id !== runId) {
            return prev;
          }
          const nextParity = nextChanges.flatMap((c) => c.parity_results ?? []);
          return {
            ...prev,
            changes: nextChanges,
            parity_results: nextParity.length > 0 ? nextParity : prev.parity_results,
          };
        });
      } catch (err) {
        setErrorState(toWorkspaceError('changes', err));
      } finally {
        setIsRefreshing(false);
      }
    },
    [selectedFaultMode],
  );

  const handleRefreshChanges = useCallback(async () => {
    if (!run || isRefreshing || isExecuting) {
      return;
    }
    setErrorState(null);
    await refreshChangesForRun(run.run_id);
  }, [run, isRefreshing, isExecuting, refreshChangesForRun]);

  const handleSubmitReview = async (
    changeId: string,
    payload: ChangeReviewRequest,
  ): Promise<boolean> => {
    if (!run || isExecuting || reviewInFlightIdsRef.current.has(changeId)) {
      return false;
    }

    const activeRunId = run.run_id;
    reviewInFlightIdsRef.current.add(changeId);
    setReviewStates((prev) => ({
      ...prev,
      [changeId]: {
        isSubmitting: true,
      },
    }));

    try {
      const response = await reviewChange(activeRunId, changeId, payload, {
        faultMode: selectedFaultMode,
      });

      setChanges((prev) =>
        prev.map((item) => (item.change_id === changeId ? response.change : item)),
      );
      setRun((prev) => {
        if (!prev || prev.run_id !== activeRunId) {
          return prev;
        }
        const baseChanges = prev.changes && prev.changes.length > 0 ? prev.changes : changes;
        const nextChanges = baseChanges.map((item) =>
          item.change_id === changeId ? response.change : item,
        );
        return {
          ...prev,
          changes: nextChanges,
          parity_results: nextChanges.flatMap((c) => c.parity_results ?? []),
          audit_head_hash: response.audit_head_hash ?? prev.audit_head_hash,
          audit_event_count: response.audit_event_count,
        };
      });

      setReviewStates((prev) => ({
        ...prev,
        [changeId]: {
          isSubmitting: false,
          success: {
            action: payload.action,
            state: response.change.state,
            reverifyTriggered: response.reverify_triggered,
            auditHeadHash: response.audit_head_hash,
            auditEventCount: response.audit_event_count,
          },
        },
      }));

      await Promise.all([refreshChangesForRun(activeRunId), fetchAuditSafe(activeRunId)]);
      return true;
    } catch (err) {
      const mapped = toWorkspaceError('review', err);
      setReviewStates((prev) => ({
        ...prev,
        [changeId]: {
          isSubmitting: false,
          error: {
            status: mapped.status,
            code: mapped.code,
            message: mapped.message,
            retryable: mapped.retryable,
            attempt: mapped.attempt,
          },
        },
      }));
      return false;
    } finally {
      reviewInFlightIdsRef.current.delete(changeId);
    }
  };

  const retryExistingRunId =
    run && run.status === 'pending' && errorState?.code !== 'RUN_NOT_FOUND'
      ? run.run_id
      : undefined;

  const triggerRetry = useCallback(
    (faultOverride?: FaultMode | null) => {
      if (!errorState) {
        return;
      }
      if (errorState.source === 'run') {
        void handleRunPipeline(retryExistingRunId, faultOverride);
      } else if (errorState.source === 'probe') {
        void handleRunFaultProbe(faultOverride);
      } else if (errorState.source === 'changes' && run) {
        setErrorState(null);
        void refreshChangesForRun(run.run_id);
      } else if (errorState.source === 'audit' && run) {
        setErrorState(null);
        void fetchAuditSafe(run.run_id, faultOverride);
      }
    },
    [
      errorState,
      retryExistingRunId,
      run,
      handleRunPipeline,
      handleRunFaultProbe,
      refreshChangesForRun,
      fetchAuditSafe,
    ],
  );

  const retryAction = (() => {
    if (!errorState) {
      return undefined;
    }
    if (errorState.source === 'run') {
      return {
        label: retryExistingRunId ? 'Retry Execute' : 'Retry Run',
        handler: () => triggerRetry(),
      };
    }
    if (errorState.source === 'probe') {
      return {
        label: 'Retry Fault Probe',
        handler: () => triggerRetry(),
      };
    }
    if (errorState.source === 'changes' && run) {
      return {
        label: 'Retry Refresh Changes',
        handler: () => triggerRetry(),
      };
    }
    if (errorState.source === 'audit' && run) {
      return {
        label: 'Retry Load Audit',
        handler: () => triggerRetry(),
      };
    }
    return undefined;
  })();

  const retryableBannerPayload =
    errorState && errorState.retryable && retryAction
      ? {
          status: errorState.status,
          code: errorState.code,
          message: errorState.message,
          attempt: errorState.attempt,
          retryLabel: retryAction.label,
        }
      : null;

  return (
    <div className="flex flex-col gap-6">
      <div
        role="tablist"
        aria-label="CodeVouch Workspace Views"
        className="flex flex-wrap items-center gap-2 border-b border-slate-800 pb-3"
      >
        <button
          type="button"
          role="tab"
          aria-selected={workspaceTab === 'evidence'}
          onClick={() => setWorkspaceTab('evidence')}
          className={`inline-flex items-center gap-2 rounded-lg border px-3.5 py-2 text-xs font-semibold transition ${
            workspaceTab === 'evidence'
              ? 'border-sky-500/60 bg-sky-500/15 text-sky-200'
              : 'border-slate-800 bg-slate-900/60 text-slate-400 hover:border-slate-700 hover:text-slate-200'
          }`}
        >
          <Layers className="h-3.5 w-3.5" />
          3-Stage Evidence Chain
        </button>

        <button
          type="button"
          role="tab"
          aria-selected={workspaceTab === 'showdown'}
          onClick={() => {
            setWorkspaceTab('showdown');
            if (!hasLoadedRuns && !isLoadingRuns) {
              void handleRefreshRuns();
            }
          }}
          className={`inline-flex items-center gap-2 rounded-lg border px-3.5 py-2 text-xs font-semibold transition ${
            workspaceTab === 'showdown'
              ? 'border-emerald-500/60 bg-emerald-500/15 text-emerald-200'
              : 'border-slate-800 bg-slate-900/60 text-slate-400 hover:border-slate-700 hover:text-slate-200'
          }`}
        >
          <BarChart3 className="h-3.5 w-3.5" />
          Baseline Showdown (B0 / B1 / B2)
        </button>
      </div>

      {workspaceTab === 'showdown' ? (
        <BaselineShowdownPanel
          runs={showdownRuns}
          isLoadingRuns={isLoadingRuns}
          runsError={runsError}
          onRefreshRuns={() => void handleRefreshRuns()}
          onDismissError={() => setRunsError(null)}
        />
      ) : (
        <>
          <SampleSelector
            selectedModule={selectedModule}
            disabled={isExecuting}
            onSelectModule={handleSelectModule}
          />

          <section
            aria-label="Run Execution Controls"
            className="flex flex-col gap-4 rounded-xl border border-slate-800 bg-slate-900/60 p-4 sm:flex-row sm:items-center sm:justify-between"
          >
            <div className="space-y-1">
              <div className="flex flex-wrap items-center gap-2">
                <h2 className="text-sm font-semibold text-slate-100">Live Pipeline Execution</h2>
                <select
                  aria-label="Select Baseline Arm"
                  disabled={isExecuting}
                  value={selectedBaseline}
                  onChange={(e) =>
                    setSelectedBaseline(e.target.value as RunResponse['baseline'])
                  }
                  className="rounded border border-slate-700 bg-slate-950 px-2 py-0.5 font-mono text-[11px] text-slate-200 focus:border-sky-500 focus:outline-none disabled:opacity-50"
                >
                  <option value="B2">baseline: B2</option>
                  <option value="B1">baseline: B1</option>
                  <option value="B0">baseline: B0</option>
                </select>
                {run && (
                  <span className="rounded border border-sky-500/40 bg-sky-500/10 px-2 py-0.5 font-mono text-[11px] text-sky-200">
                    run_id: {run.run_id}
                  </span>
                )}
              </div>
          <p className="text-xs text-slate-400">
            Calls <code className="font-mono">POST /api/runs</code> then{' '}
            <code className="font-mono">POST /api/runs/{'{run_id}'}/execute</code> for{' '}
            <span className="font-mono text-slate-200">{selectedModule}</span>.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          <label className="inline-flex cursor-pointer items-center gap-2 rounded-lg border border-slate-700 bg-slate-950 px-3 py-1.5 text-xs text-slate-200">
            <input
              type="checkbox"
              checked={compareLegacy}
              disabled={isExecuting}
              onChange={(e) => setCompareLegacy(e.target.checked)}
              className="h-3.5 w-3.5 rounded border-slate-600 bg-slate-900 text-sky-500 focus:ring-sky-500"
            />
            <span className="font-mono">compare_legacy</span>
          </label>

          <label className="inline-flex cursor-pointer items-center gap-2 rounded-lg border border-slate-700 bg-slate-950 px-3 py-1.5 text-xs text-slate-200">
            <input
              type="checkbox"
              checked={enableRepair}
              disabled={isExecuting}
              onChange={(e) => setEnableRepair(e.target.checked)}
              className="h-3.5 w-3.5 rounded border-slate-600 bg-slate-900 text-sky-500 focus:ring-sky-500"
            />
            <span className="font-mono">enable_repair</span>
          </label>

          {run && (
            <button
              type="button"
              disabled={isExecuting}
              onClick={() => resetRunState()}
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-xs font-medium text-slate-300 transition hover:border-slate-600 hover:text-white disabled:opacity-50"
            >
              <RotateCcw className="h-3.5 w-3.5" />
              Reset Run
            </button>
          )}

          <button
            type="button"
            disabled={isExecuting}
            onClick={() => void handleRunPipeline()}
            className="inline-flex items-center gap-2 rounded-lg border border-emerald-500/50 bg-emerald-500/15 px-4 py-2 text-xs font-semibold text-emerald-200 transition hover:bg-emerald-500/25 disabled:cursor-not-allowed disabled:opacity-50"
          >
            <Play className="h-3.5 w-3.5" />
            {isExecuting ? 'Running…' : `Create & Execute ${selectedModule}`}
          </button>
        </div>
      </section>

      <FaultRecoveryPanel
        selectedFaultMode={selectedFaultMode}
        activeRunId={run?.run_id ?? null}
        isBusy={isExecuting || isRefreshing}
        isProbing={isProbing}
        probeResult={probeResult}
        retryableError={retryableBannerPayload}
        onSelectFaultMode={setSelectedFaultMode}
        onRunFaultProbe={() => void handleRunFaultProbe()}
        onResumeRetry={() => triggerRetry()}
        onClearFaultAndResume={() => {
          setSelectedFaultMode(null);
          triggerRetry(null);
        }}
      />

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
          onReset={() => setErrorState(null)}
          resetLabel="Dismiss Error"
        />
      )}

      {isExecuting ? (
        <LoadingState
          title={executionPhaseLabel || `Executing ${selectedModule}…`}
          description="Waiting for backend Stage 1 rule extraction, Stage 2 characterization, and Stage 3 Java BigDecimal verification."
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
              ? `Module ${run.module} · Stage ${activeStage.step} (${activeStage.title}) · ${rules.length} rules · ${changes.length} ChangeUnits`
              : `Bundled read-only ${activeSample.filename} (${lineCount} lines) loaded. Click Create & Execute ${selectedModule} to run the live pipeline.`
          }
          badgeText={run ? `status: ${run.status}` : 'Ready'}
        />
      )}

      <section className="flex flex-col gap-3">
        <div className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
          <div className="flex items-center gap-2 text-sm font-medium text-slate-200">
            <Layers className="h-4 w-4 text-sky-400" />
            <span>3-Stage Evidence Chain</span>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <button
              type="button"
              onClick={() => setCurrentStage((prev) => Math.max(1, prev - 1))}
              disabled={currentStage === 1}
              className="inline-flex items-center gap-1 rounded-md border border-slate-700 bg-slate-900 px-2.5 py-1 text-xs font-medium text-slate-200 transition hover:bg-slate-800 disabled:cursor-not-allowed disabled:opacity-40"
            >
              <ArrowLeft className="h-3.5 w-3.5" />
              Prev
            </button>
            <button
              type="button"
              onClick={() =>
                setCurrentStage((prev) => Math.min(EVIDENCE_STAGES.length, prev + 1))
              }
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
          pendingStages={pendingStages}
          errorStages={errorStages}
          stageStatusLabels={stageStatusLabels}
          onSelectStage={setCurrentStage}
        />
      </section>

      {currentStage === 1 && (
        <Stage1RulesPanel
          run={run}
          rules={rules}
          audit={audit}
          onJumpToSource={handleJumpToSource}
        />
      )}

      {currentStage === 2 && (
        <Stage2ParityPanel
          run={run}
          parityResults={parityResults}
          compareLegacyEnabled={compareLegacy}
          onJumpToSource={handleJumpToSource}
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
          onJumpToSource={handleJumpToSource}
          onRefreshChanges={() => void handleRefreshChanges()}
          onRefreshAudit={() => {
            if (run) {
              void fetchAuditSafe(run.run_id);
            }
          }}
          onSubmitReview={handleSubmitReview}
        />
      )}

      <section
        ref={sourceViewerRef}
        aria-label="COBOL and Copybook Source Inspector"
        className="flex flex-col gap-3"
      >
        <div className="flex flex-col gap-2 rounded-xl border border-slate-800 bg-slate-900/60 px-4 py-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex flex-wrap items-center gap-2 text-sm font-medium text-slate-200">
              <Code2 className="h-4 w-4 text-sky-400" />
              <span className="font-mono">{resolvedSource.filename}</span>
              <span className="rounded border border-slate-700 bg-slate-950 px-2 py-0.5 text-[11px] font-mono text-slate-400">
                {lineCount} lines
              </span>
              <span className="rounded border border-emerald-500/30 bg-emerald-500/10 px-2 py-0.5 text-[11px] text-emerald-300">
                {resolvedSource.isCopybook ? 'Read-Only Copybook' : 'Read-Only Bundled Source'}
              </span>
            </div>

            {highlightedTarget && (
              <div className="flex items-center gap-2">
                <span className="inline-flex items-center gap-1 rounded-full border border-sky-500/40 bg-sky-500/10 px-2.5 py-0.5 font-mono text-[11px] text-sky-200">
                  <LocateFixed className="h-3 w-3" />
                  {highlightedTarget.file}:{highlightedTarget.start}
                  {highlightedTarget.end && highlightedTarget.end !== highlightedTarget.start
                    ? `-${highlightedTarget.end}`
                    : ''}
                  {highlightedTarget.label ? ` · ${highlightedTarget.label}` : ''}
                </span>
                <button
                  type="button"
                  onClick={() => setHighlightedTarget(null)}
                  className="rounded border border-slate-700 bg-slate-950 px-2 py-0.5 text-[11px] text-slate-300 hover:text-white"
                >
                  Clear Highlight
                </button>
              </div>
            )}
          </div>

          <div className="flex flex-wrap items-center gap-1.5">
            {availableSourceFiles.map((file) => {
              const isActive = resolvedSource.filename.toUpperCase() === file.toUpperCase();
              return (
                <button
                  key={file}
                  type="button"
                  onClick={() => {
                    setActiveSourceFile(file);
                    setSourceJumpNotice(null);
                    if (
                      highlightedTarget &&
                      highlightedTarget.file.toUpperCase() !== file.toUpperCase()
                    ) {
                      setHighlightedTarget(null);
                    }
                  }}
                  className={`rounded-md border px-2.5 py-1 font-mono text-xs transition ${
                    isActive
                      ? 'border-sky-500/60 bg-sky-500/15 text-sky-200'
                      : 'border-slate-800 bg-slate-950 text-slate-400 hover:border-slate-700 hover:text-slate-200'
                  }`}
                >
                  {file}
                </button>
              );
            })}
          </div>

          {sourceJumpNotice && (
            <p className="text-xs text-amber-300">{sourceJumpNotice}</p>
          )}
        </div>

        <CodeEditor
          value={resolvedSource.source}
          language="plaintext"
          theme="vs-dark"
          height="420px"
          readOnly
          highlightedRange={
            highlightedTarget &&
            highlightedTarget.file.toUpperCase() === resolvedSource.filename.toUpperCase()
              ? {
                  startLine: highlightedTarget.start,
                  endLine: highlightedTarget.end,
                }
              : null
          }
          highlightTone={highlightedTarget?.tone ?? 'info'}
        />
      </section>
        </>
      )}
    </div>
  );
}

export default CodeWorkspace;
