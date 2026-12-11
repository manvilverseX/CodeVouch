'use client';

import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import BaselineShowdownPanel from '@/components/BaselineShowdownPanel';
import OverviewView from '@/components/OverviewView';
import ResultsEvidenceView, {
  type EvidenceSectionTab,
} from '@/components/ResultsEvidenceView';
import type { SourceJumpTarget } from '@/components/RiskCard';
import ScrollFlowLines from '@/components/ScrollFlowLines';
import { summarizeParityResults, type PerChangeReviewUiState } from '@/components/StagePanels';
import TopNavHeader, { type WorkspaceView } from '@/components/TopNavHeader';
import VerificationWorkspaceView, {
  type WorkspaceErrorPayload,
} from '@/components/VerificationWorkspaceView';
import {
  BUNDLED_COBOL_SAMPLES,
  resolveBundledSource,
  type SampleModuleId,
} from '@/data/mock-samples';
import {
  ApiClientError,
  createRun,
  executeRun,
  getHealth,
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
  HealthResponse,
  ParityResult,
  RunResponse,
} from '@/lib/api-types';

function toWorkspaceError(
  source: WorkspaceErrorPayload['source'],
  err: unknown,
): WorkspaceErrorPayload {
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

function toSampleModuleId(moduleName: string): SampleModuleId {
  return moduleName.toUpperCase() === 'INTCALC' ? 'INTCALC' : 'VALENGN';
}

/**
 * Top-level client shell coordinating CodeVouch's four separated enterprise views
 * (`Overview`, `Verification Workspace`, `Evidence & Audit`, `Benchmark Analytics`)
 * while preserving active run state, API contracts, and per-change reviews across navigation.
 */
export function CodeWorkspace() {
  const [activeView, setActiveView] = useState<WorkspaceView>('overview');
  const [activeEvidenceTab, setActiveEvidenceTab] =
    useState<EvidenceSectionTab>('comparison');

  const [selectedModule, setSelectedModule] = useState<SampleModuleId>('VALENGN');
  const [selectedBaseline, setSelectedBaseline] = useState<RunResponse['baseline']>('B2');
  const [enableRepair, setEnableRepair] = useState<boolean>(false);
  const [compareLegacy, setCompareLegacy] = useState<boolean>(true);
  const [selectedFaultMode, setSelectedFaultMode] = useState<FaultMode | null>(null);
  const [currentStage, setCurrentStage] = useState<number>(1);

  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [run, setRun] = useState<RunResponse | null>(null);
  const [liveRuns, setLiveRuns] = useState<RunResponse[]>([]);
  const [isLoadingRuns, setIsLoadingRuns] = useState<boolean>(false);
  const [runsError, setRunsError] = useState<WorkspaceErrorPayload | null>(null);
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
  const [errorState, setErrorState] = useState<WorkspaceErrorPayload | null>(null);

  const [activeSourceFile, setActiveSourceFile] = useState<string>(
    BUNDLED_COBOL_SAMPLES.VALENGN.filename,
  );
  const [highlightedTarget, setHighlightedTarget] = useState<SourceJumpTarget | null>(null);
  const [sourceJumpNotice, setSourceJumpNotice] = useState<string | null>(null);
  const [scrollMetrics, setScrollMetrics] = useState<{ scrollY: number; progress: number }>({
    scrollY: 0,
    progress: 0,
  });

  const inFlightRef = useRef<boolean>(false);
  const reviewInFlightIdsRef = useRef<Set<string>>(new Set());
  const sourceViewerRef = useRef<HTMLElement>(null);

  useEffect(() => {
    if (typeof window === 'undefined') {
      return;
    }

    let rafId: number | null = null;
    const updateScroll = () => {
      rafId = null;
      const y = window.scrollY;
      const docHeight = document.documentElement.scrollHeight - window.innerHeight;
      const pct = docHeight > 0 ? Math.min(100, Math.max(0, (y / docHeight) * 100)) : 0;
      setScrollMetrics({ scrollY: y, progress: pct });
    };

    const scheduleUpdate = () => {
      if (rafId === null) {
        rafId = window.requestAnimationFrame(updateScroll);
      }
    };

    updateScroll();
    window.addEventListener('scroll', scheduleUpdate, { passive: true });
    window.addEventListener('resize', scheduleUpdate, { passive: true });
    return () => {
      window.removeEventListener('scroll', scheduleUpdate);
      window.removeEventListener('resize', scheduleUpdate);
      if (rafId !== null) {
        window.cancelAnimationFrame(rafId);
      }
    };
  }, [activeView]);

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
          return `Match (${paritySummary.matchCount}) · Uncompared`;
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

  // Load initial health & recent runs non-destructively on mount
  useEffect(() => {
    let active = true;
    void (async () => {
      try {
        const h = await getHealth();
        if (active) {
          setHealth(h);
        }
      } catch {
        // Leave health null cleanly when backend is offline
      }

      if (active) {
        await handleRefreshRuns();
      }
    })();
    return () => {
      active = false;
    };
  }, [handleRefreshRuns]);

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

  const handleJumpToSource = useCallback((target: SourceJumpTarget) => {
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
  }, []);

  const handleOpenInFullExplorer = useCallback(
    (target: SourceJumpTarget) => {
      handleJumpToSource(target);
      setActiveView('workspace');
      window.setTimeout(() => {
        sourceViewerRef.current?.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
      }, 60);
    },
    [handleJumpToSource],
  );

  const handleRunPipeline = useCallback(
    async (
      reuseRunId?: string,
      faultOverride?: FaultMode | null,
      moduleOverride?: SampleModuleId,
    ) => {
      if (inFlightRef.current) {
        return;
      }
      const targetModule = moduleOverride ?? selectedModule;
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
            `Creating run for ${targetModule} (baseline ${selectedBaseline})…`,
          );
          const created = await createRun(
            {
              module: targetModule,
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

  const handleStartModuleFromOverview = useCallback(
    (moduleId: SampleModuleId) => {
      if (inFlightRef.current || isExecuting) {
        return;
      }
      setSelectedModule(moduleId);
      setCurrentStage(1);
      resetRunState(moduleId);
      setActiveView('workspace');
      void handleRunPipeline(undefined, undefined, moduleId);
    },
    [isExecuting, handleRunPipeline],
  );

  const handleOpenModuleWorkspace = useCallback(
    (moduleId: SampleModuleId) => {
      if (!inFlightRef.current && !isExecuting && moduleId !== selectedModule) {
        setSelectedModule(moduleId);
        setCurrentStage(1);
        resetRunState(moduleId);
      }
      setActiveView('workspace');
    },
    [isExecuting, selectedModule],
  );

  const handleInspectRun = useCallback(
    (targetRun: RunResponse) => {
      const modId = toSampleModuleId(targetRun.module);
      setSelectedModule(modId);
      setSelectedBaseline(targetRun.baseline);
      setRun(targetRun);
      setRules(targetRun.rules ?? []);
      setChanges(targetRun.changes ?? []);
      setReviewStates({});
      setErrorState(null);
      setActiveSourceFile(BUNDLED_COBOL_SAMPLES[modId].filename);
      setHighlightedTarget(null);
      setSourceJumpNotice(null);
      setActiveEvidenceTab('comparison');
      setActiveView('evidence');
      void fetchAuditSafe(targetRun.run_id);
      void (async () => {
        try {
          const latestChanges = await listRunChanges(targetRun.run_id, {
            faultMode: selectedFaultMode,
          });
          setChanges(latestChanges.changes ?? []);
        } catch {
          // Keep RunResponse embedded changes if listRunChanges fails
        }
      })();
    },
    [fetchAuditSafe, selectedFaultMode],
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

  const handleNavigate = (view: WorkspaceView) => {
    setActiveView(view);
    if (view === 'analytics' && !hasLoadedRuns && !isLoadingRuns) {
      void handleRefreshRuns();
    }
  };

  const handleOpenEvidenceStage = (step: number) => {
    if (step === 1) {
      setActiveEvidenceTab('rules');
    } else if (step === 2) {
      setActiveEvidenceTab('comparison');
    } else {
      setActiveEvidenceTab('review');
    }
    setActiveView('evidence');
  };

  return (
    <div className="relative min-h-screen bg-[#4A0D14]">
      <ScrollFlowLines />
      <TopNavHeader
        activeView={activeView}
        activeRun={run}
        health={health}
        scrollY={scrollMetrics.scrollY}
        scrollProgress={scrollMetrics.progress}
        onNavigate={handleNavigate}
      />

      {activeView === 'overview' ? (
        <main className="relative z-10">
          <OverviewView
            selectedModule={selectedModule}
            runs={showdownRuns}
            isLoadingRuns={isLoadingRuns}
            isExecuting={isExecuting}
            scrollY={scrollMetrics.scrollY}
            runsError={runsError}
            onStartNewVerification={() => setActiveView('workspace')}
            onStartModuleVerification={handleStartModuleFromOverview}
            onOpenModuleWorkspace={handleOpenModuleWorkspace}
            onInspectRun={handleInspectRun}
            onRefreshRuns={() => void handleRefreshRuns()}
            onDismissRunsError={() => setRunsError(null)}
            onNavigate={handleNavigate}
          />
        </main>
      ) : (
        <main className="relative z-10 mx-auto max-w-7xl px-4 py-8 sm:px-6">
          {activeView === 'workspace' && (
            <VerificationWorkspaceView
              selectedModule={selectedModule}
              selectedBaseline={selectedBaseline}
              enableRepair={enableRepair}
              compareLegacy={compareLegacy}
              selectedFaultMode={selectedFaultMode}
              currentStage={currentStage}
              run={run}
              rules={rules}
              changes={changes}
              isExecuting={isExecuting}
              isRefreshing={isRefreshing}
              isProbing={isProbing}
              executionPhaseLabel={executionPhaseLabel}
              probeResult={probeResult}
              errorState={errorState}
              retryAction={retryAction}
              retryableBannerPayload={retryableBannerPayload}
              completedStages={completedStages}
              pendingStages={pendingStages}
              errorStages={errorStages}
              stageStatusLabels={stageStatusLabels}
              activeSourceFile={activeSourceFile}
              highlightedTarget={highlightedTarget}
              sourceJumpNotice={sourceJumpNotice}
              sourceViewerRef={sourceViewerRef}
              onNavigate={handleNavigate}
              onSelectModule={handleSelectModule}
              onSelectBaseline={setSelectedBaseline}
              onToggleCompareLegacy={setCompareLegacy}
              onToggleEnableRepair={setEnableRepair}
              onSelectFaultMode={setSelectedFaultMode}
              onSelectStage={setCurrentStage}
              onRunPipeline={() => void handleRunPipeline()}
              onResetRun={() => resetRunState()}
              onRunFaultProbe={() => void handleRunFaultProbe()}
              onResumeRetry={() => triggerRetry()}
              onClearFaultAndResume={() => {
                setSelectedFaultMode(null);
                triggerRetry(null);
              }}
              onDismissError={() => setErrorState(null)}
              onSelectSourceFile={(file) => {
                setActiveSourceFile(file);
                setSourceJumpNotice(null);
                if (
                  highlightedTarget &&
                  highlightedTarget.file.toUpperCase() !== file.toUpperCase()
                ) {
                  setHighlightedTarget(null);
                }
              }}
              onClearHighlight={() => setHighlightedTarget(null)}
              onOpenEvidenceStage={handleOpenEvidenceStage}
            />
          )}

          {activeView === 'evidence' && (
            <ResultsEvidenceView
              selectedModule={selectedModule}
              run={run}
              rules={rules}
              changes={changes}
              parityResults={parityResults}
              audit={audit}
              auditPending={auditPending}
              compareLegacyEnabled={compareLegacy}
              reviewStates={reviewStates}
              isRefreshing={isRefreshing}
              isExecuting={isExecuting}
              activeEvidenceTab={activeEvidenceTab}
              highlightedTarget={highlightedTarget}
              activeSourceFile={activeSourceFile}
              sourceJumpNotice={sourceJumpNotice}
              onChangeEvidenceTab={setActiveEvidenceTab}
              onNavigate={handleNavigate}
              onJumpToSource={handleJumpToSource}
              onOpenInFullExplorer={handleOpenInFullExplorer}
              onClearHighlight={() => setHighlightedTarget(null)}
              onRefreshChanges={() => void handleRefreshChanges()}
              onRefreshAudit={() => {
                if (run) {
                  void fetchAuditSafe(run.run_id);
                }
              }}
              onSubmitReview={handleSubmitReview}
            />
          )}

          {activeView === 'analytics' && (
            <BaselineShowdownPanel
              runs={showdownRuns}
              isLoadingRuns={isLoadingRuns}
              runsError={runsError}
              onRefreshRuns={() => void handleRefreshRuns()}
              onDismissError={() => setRunsError(null)}
              onBackToOverview={() => setActiveView('overview')}
              onOpenWorkspaceForArm={(arm) => {
                setSelectedBaseline(arm);
                setActiveView('workspace');
              }}
            />
          )}
        </main>
      )}
    </div>
  );
}

export default CodeWorkspace;
