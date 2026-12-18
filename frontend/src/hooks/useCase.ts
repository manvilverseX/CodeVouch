'use client';

import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import {
  ApiClientError,
  checkGeminiKey,
  createRun,
  executeRun,
  getRun,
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
  RunResponse,
} from '@/lib/api-types';
import { readApiKey, storeApiKey } from '@/lib/api-key';
import { dedupeParity, readCase, type CaseError } from '@/lib/case-data';
import type { SampleModuleId } from '@/data/cobol-samples';

export interface RunOptions {
  baseline: RunResponse['baseline'];
  compareLegacy: boolean;
  enableRepair: boolean;
  generateStage2Inputs: boolean;
}

const DEFAULT_OPTIONS: RunOptions = {
  baseline: 'B2',
  compareLegacy: true,
  enableRepair: true,
  // The backend defaults this to false, so the full workflow has to ask for it.
  generateStage2Inputs: true,
};

function toError(source: CaseError['source'], err: unknown): CaseError {
  if (err instanceof ApiClientError) {
    const { status, code, message, retryable, attempt } = err;
    return { source, status, code, message, retryable, attempt };
  }
  return {
    source,
    status: 0,
    code: err instanceof Error ? 'NETWORK_ERROR' : 'UNKNOWN_ERROR',
    message: 'The server could not be reached. It may be starting up. Wait a minute, then try again.',
    retryable: err instanceof Error,
    attempt: 1,
  };
}

const POLL_MS = 5_000;
/** Gives up on a run the backend still calls "running" after this long. */
const POLL_LIMIT_MS = 20 * 60_000;

/** A host can cut a long request while the run goes on behind it. Those errors carry no CodeVouch code. */
const connectionLost = (err: unknown) =>
  !(err instanceof ApiClientError) || ['HTTP_502', 'HTTP_503', 'HTTP_504', 'HTTP_524', 'INVALID_JSON_RESPONSE'].includes(err.code);

/** Waits for a run whose connection dropped. Null when it never started or cannot be read. */
async function waitForRun(runId: string): Promise<RunResponse | null> {
  const end = Date.now() + POLL_LIMIT_MS;
  let misses = 0;
  while (Date.now() < end && misses < 6) {
    await new Promise((resolve) => setTimeout(resolve, POLL_MS));
    const saved = await getRun(runId).catch(() => null);
    misses = saved ? 0 : misses + 1;
    if (saved && saved.status !== 'running') return saved.status === 'completed' ? saved : null;
  }
  return null;
}

const toModule = (name: string): SampleModuleId =>
  name.toUpperCase() === 'INTCALC' ? 'INTCALC' : 'VALENGN';

/** The newest finished run, or the newest of any status when none has finished. */
const newestFor = (runs: RunResponse[], moduleId: SampleModuleId) => {
  const own = runs
    .filter((r) => toModule(r.module) === moduleId)
    .sort((a, b) => b.created_at.localeCompare(a.created_at));
  return own.find((r) => r.status === 'completed') ?? own[0] ?? null;
};

/** All case state and every backend call. The screens only render what this returns. */
export function useCase() {
  // VALENGN first: it is the module with saved runs in a fresh checkout's demo data.
  const [module, setModule] = useState<SampleModuleId>('VALENGN');
  const [options, setOptions] = useState<RunOptions>(DEFAULT_OPTIONS);
  const [faultMode, setFaultMode] = useState<FaultMode | null>(null);

  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [healthChecked, setHealthChecked] = useState(false);
  const [runs, setRuns] = useState<RunResponse[]>([]);
  const [runsState, setRunsState] = useState<'loading' | 'ready' | 'error'>('loading');

  const [run, setRun] = useState<RunResponse | null>(null);
  const [rules, setRules] = useState<ExtractedRule[]>([]);
  const [changes, setChanges] = useState<ChangeUnit[]>([]);
  const [audit, setAudit] = useState<AuditTrailResponse | null>(null);
  const [auditState, setAuditState] = useState<'idle' | 'loading' | 'ready' | 'none'>('idle');

  const [executingSince, setExecutingSince] = useState<number | null>(null);
  const [refreshing, setRefreshing] = useState(false);
  const [probing, setProbing] = useState(false);
  const [probeResult, setProbeResult] = useState<unknown>(null);
  const [error, setError] = useState<CaseError | null>(null);

  const [apiKey, setApiKey] = useState('');
  // After mount, so the server and the browser render the same first page.
  useEffect(() => setApiKey(readApiKey()), []);
  const keyRequired = health?.services?.gemini === 'user_key';

  const inFlight = useRef(false);
  const reviewing = useRef(new Set<string>());
  // Answers for a run that is no longer open are dropped.
  const openId = useRef<string | null>(null);

  const selectedModule = useRef<SampleModuleId | null>(null);
  const auditRequest = useRef(0);
  const changeRequest = useRef(0);
  const listRequest = useRef(0);

  const executing = executingSince !== null;

  const loadAudit = useCallback(
    async (runId: string, fault: FaultMode | null = null): Promise<AuditTrailResponse | null> => {
      const request = ++auditRequest.current;
      setAuditState('loading');
      try {
        const trail = await getRunAudit(runId, undefined, { faultMode: fault });
        if (openId.current !== runId || request !== auditRequest.current) return null;
        setAudit(trail);
        setAuditState('ready');
        return trail;
      } catch (err) {
        if (openId.current !== runId || request !== auditRequest.current) return null;
        setAudit(null);
        setAuditState('none');
        if (!(err instanceof ApiClientError && err.status === 404)) setError(toError('audit', err));
        return null;
      }
    },
    [],
  );

  const loadChanges = useCallback(async (runId: string, fault: FaultMode | null = null) => {
    const request = ++changeRequest.current;
    setRefreshing(true);
    try {
      const next = (await listRunChanges(runId, { faultMode: fault })).changes ?? [];
      if (openId.current === runId && request === changeRequest.current) setChanges(next);
    } catch (err) {
      if (openId.current === runId && request === changeRequest.current) setError(toError('changes', err));
    } finally {
      if (request === changeRequest.current) setRefreshing(false);
    }
  }, []);

  const openRun = useCallback(
    (target: RunResponse) => {
      if (inFlight.current) return;
      openId.current = target.run_id;
      setModule(toModule(target.module));
      setRun(target);
      setRules(target.rules ?? []);
      setChanges(target.changes ?? []);
      setAudit(null);
      setError(null);
      void loadAudit(target.run_id);
      void loadChanges(target.run_id);
    },
    [loadAudit, loadChanges],
  );

  const closeRun = useCallback(() => {
    if (inFlight.current) return;
    openId.current = null;
    setRun(null);
    setRules([]);
    setChanges([]);
    setAudit(null);
    setAuditState('idle');
    setError(null);
  }, []);

  const refreshRuns = useCallback(async (): Promise<RunResponse[]> => {
    const request = ++listRequest.current;
    setRunsState('loading');
    try {
      const fetched = await listRuns();
      if (request !== listRequest.current) return [];
      if (!inFlight.current && reviewing.current.size === 0) setRuns(fetched);
      setRunsState('ready');
      return fetched;
    } catch (err) {
      if (request !== listRequest.current) return [];
      setRunsState('error');
      setError(toError('runs', err));
      return [];
    }
  }, []);

  // Restore saved evidence independently of the health check. Respect clicks during cold starts.
  const restore = useCallback(() => {
    setHealthChecked(false);
    void getHealth().catch(() => null).then((result) => {
      setHealth(result);
      setHealthChecked(true);
    });
    void refreshRuns().then((saved) => {
      if (openId.current !== null || inFlight.current) return;
      const newest = selectedModule.current
        ? newestFor(saved, selectedModule.current)
        : newestFor(saved, 'VALENGN') ?? newestFor(saved, 'INTCALC');
      if (newest) openRun(newest);
    });
  }, [refreshRuns, openRun]);

  const started = useRef(false);
  useEffect(() => {
    if (started.current) return;
    started.current = true;
    restore();
  }, [restore]);

  const selectModule = useCallback(
    (next: SampleModuleId) => {
      if (inFlight.current || next === module) return;
      selectedModule.current = next;
      setModule(next);
      const saved = newestFor(runs, next);
      if (saved) openRun(saved);
      else closeRun();
    },
    [module, runs, openRun, closeRun],
  );

  const startRun = useCallback(
    async (resumeId?: string, faultOverride?: FaultMode | null) => {
      if (inFlight.current) return;
      if (keyRequired && !apiKey) {
        setError({
          source: 'run',
          status: 0,
          code: 'GEMINI_API_KEY_REQUIRED',
          message: 'Add your Gemini API key on the Intake screen, then start the run.',
          retryable: false,
          attempt: 1,
        });
        return;
      }
      const fault = faultOverride === undefined ? faultMode : faultOverride;
      inFlight.current = true;
      setExecutingSince(Date.now());
      setError(null);
      try {
        let runId = resumeId;
        if (!runId) {
          const created = await createRun(
            { module, baseline: options.baseline, fault_mode: fault },
            { faultMode: fault },
          );
          runId = created.run_id;
          openId.current = runId;
          setRun(created);
          setRuns((prev) => [created, ...prev]);
          setRules([]);
          setChanges([]);
          setAudit(null);
          setAuditState('idle');
        }
        const done = await executeRun(
          runId,
          {
            enable_repair: options.enableRepair,
            compare_legacy: options.compareLegacy,
            // Stage 2 runs only beside the COBOL comparison.
            generate_stage2_inputs: options.compareLegacy && options.generateStage2Inputs,
          },
          { faultMode: fault, apiKey: apiKey || undefined },
        ).catch(async (err: unknown) => {
          const saved = connectionLost(err) ? await waitForRun(runId as string) : null;
          if (!saved) throw err;
          return { run: saved, rules: saved.rules, changes: saved.changes };
        });
        openId.current = done.run.run_id;
        setRun(done.run);
        setRuns((prev) => prev.map((r) => (r.run_id === done.run.run_id ? done.run : r)));
        setRules(done.rules ?? done.run.rules ?? []);
        setChanges(done.changes ?? done.run.changes ?? []);
        await loadAudit(done.run.run_id, fault);
      } catch (err) {
        if (err instanceof ApiClientError) {
          if (err.code === 'RUN_NOT_FOUND') {
            openId.current = null;
            setRun(null);
            setChanges([]);
            setRules([]);
            setAudit(null);
            setAuditState('idle');
          }
          else if (openId.current) {
            // The backend saved the failure; show its record of the run, not a guess.
            const id = openId.current;
            const saved = await getRun(id).catch(() => null);
            if (saved && openId.current === id) {
              setRun(saved);
              setRules(saved.rules ?? []);
              setChanges(saved.changes ?? []);
              setRuns((prev) => prev.map((r) => (r.run_id === id ? saved : r)));
              await loadAudit(id);
            }
          }
        }
        setError(toError('run', err));
      } finally {
        inFlight.current = false;
        setExecutingSince(null);
      }
    },
    [module, options, faultMode, loadAudit, apiKey, keyRequired],
  );

  /** Keeps the key only if Google accepts it. Resolves to the error to show, or null. */
  const addApiKey = useCallback(async (key: string): Promise<string | null> => {
    const clean = key.trim();
    try {
      await checkGeminiKey(clean);
    } catch (err) {
      return toError('run', err).message;
    }
    storeApiKey(clean);
    setApiKey(clean);
    return null;
  }, []);

  const removeApiKey = useCallback(() => {
    storeApiKey('');
    setApiKey('');
  }, []);

  const probe = useCallback(
    async (faultOverride?: FaultMode | null) => {
      if (probing || inFlight.current) return;
      const fault = faultOverride === undefined ? faultMode : faultOverride;
      setProbeResult(null);
      setProbing(true);
      setError(null);
      try {
        // A throwaway id: the backend refuses to add probe events to a real run (409).
        const id = `probe-${crypto.randomUUID?.() ?? Date.now()}`;
        setProbeResult(await probeFaultRecovery(id, { faultMode: fault }));
      } catch (err) {
        setError(toError('probe', err));
      } finally {
        setProbing(false);
      }
    },
    [probing, faultMode],
  );

  /** Resolves to the updated change, or to the error the backend gave. */
  const review = useCallback(
    async (
      changeId: string,
      payload: ChangeReviewRequest,
    ): Promise<{ change: ChangeUnit } | { error: CaseError } | null> => {
      if (!run || inFlight.current || reviewing.current.has(changeId)) return null;
      const runId = run.run_id;
      reviewing.current.add(changeId);
      try {
        const res = await reviewChange(runId, changeId, payload, { faultMode });
        if (openId.current === runId) {
          const hasServerChanges = Array.isArray(res.changes) && res.changes.length > 0;
          const mergeChanges = (list: ChangeUnit[]) =>
            hasServerChanges
              ? res.changes!
              : list.map((c) => (c.change_id === changeId ? res.change : c));
          ++changeRequest.current;
          setRefreshing(false);
          setChanges((prev) => mergeChanges(prev));
          const patch = (r: RunResponse): RunResponse => {
            if (r.run_id !== runId) return r;
            const nextChanges = mergeChanges(r.changes ?? []);
            const nextAccepted = nextChanges.filter((c) => c.state === 'accepted').length;
            return {
              ...r,
              changes: nextChanges,
              java_code: res.java_code ?? r.java_code,
              parity_results: dedupeParity(nextChanges),
              human_accepted: res.human_accepted ?? (nextChanges.length > 0 && nextAccepted === nextChanges.length),
              accepted_change_count: res.accepted_change_count ?? nextAccepted,
              total_change_count: res.total_change_count ?? nextChanges.length,
              audit_head_hash: res.audit_head_hash ?? r.audit_head_hash,
              audit_event_count: res.audit_event_count,
            };
          };
          setRun((prev) => (prev ? patch(prev) : prev));
          setRuns((prev) => prev.map(patch));
          if (!hasServerChanges && res.reverify_triggered) {
            void loadChanges(runId);
          }
          void loadAudit(runId);
        }
        return { change: res.change };
      } catch (err) {
        return { error: toError('review', err) };
      } finally {
        reviewing.current.delete(changeId);
      }
    },
    [run, faultMode, loadAudit],
  );

  /** Repeats whatever failed. A run that was created but not executed or that failed is resumed, not recreated. */
  const retry = useCallback(
    (faultOverride?: FaultMode | null) => {
      if (!error) return;
      if (error.source === 'run') {
        void startRun(run?.status === 'pending' || run?.status === 'failed' ? run.run_id : undefined, faultOverride);
        return;
      }
      setError(null);
      if (error.source === 'probe') void probe(faultOverride);
      else if (error.source === 'runs') restore();
      else if (error.source === 'changes' && run) void loadChanges(run.run_id);
      else if (error.source === 'audit' && run) void loadAudit(run.run_id);
    },
    [error, run, startRun, probe, restore, loadChanges, loadAudit],
  );

  const ownAudit = audit && run && audit.run_id === run.run_id ? audit : null;
  const facts = useMemo(() => readCase(run, changes, ownAudit), [run, changes, ownAudit]);

  return {
    module,
    selectModule,
    options,
    setOptions,
    faultMode,
    setFaultMode,
    health,
    healthChecked,
    apiKey,
    keyRequired,
    addApiKey,
    removeApiKey,
    runs,
    runsState,
    refreshRuns,
    run,
    rules,
    changes,
    audit: ownAudit,
    auditState,
    facts,
    executing,
    executingSince,
    refreshing,
    probing,
    probeResult,
    error,
    dismissError: () => setError(null),
    openRun,
    closeRun,
    startRun,
    probe,
    review,
    retry,
    reloadChanges: () => (run ? loadChanges(run.run_id) : Promise.resolve()),
    reloadAudit: () => (run ? loadAudit(run.run_id) : Promise.resolve(null)),
  };
}

export type CaseController = ReturnType<typeof useCase>;
