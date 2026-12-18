'use client';

import { motion } from 'framer-motion';
import { useEffect, useState } from 'react';
import { listManualChecks, type ManualCheckRecord } from '@/lib/api-client';
import { StatusNote } from '../bits';
import { Count } from '../fx';
import { EVAL_SNAPSHOT, type MedMinMaxStat } from '@/data/eval-snapshot';
import type { SampleModuleId } from '@/data/cobol-samples';
import type { CaseController } from '@/hooks/useCase';
import type { RunResponse } from '@/lib/api-types';
import { ledgerTotals, parityScore } from '@/lib/case-data';
import { formatDuration } from '@/lib/format';

const ARM_COPY = {
  B0: { label: 'One-shot prompt', blurb: 'Source + copybooks, single call' },
  B1: { label: 'Compiler feedback', blurb: 'Same retry budget, compiler errors only' },
  B2: { label: 'CodeVouch', blurb: 'Rules → characterization tests → bounded repair' },
} as const;

const range = (s: MedMinMaxStat, show: (v: string) => string) =>
  s.min === s.max ? show(s.median) : `${show(s.median)} (${show(s.min)}–${show(s.max)})`;

export default function Baseline({
  c,
  onNext,
  onOpenRun,
}: {
  c: CaseController;
  onNext: () => void;
  onOpenRun: (r: RunResponse) => void;
}) {
  const [module, setModule] = useState<SampleModuleId>('INTCALC');
  const [manualChecks, setManualChecks] = useState<ManualCheckRecord[]>([]);
  useEffect(() => {
    void listManualChecks().then((rows) => setManualChecks(rows.filter((r) => r.module === module)));
  }, [module]);
  const arms = EVAL_SNAPSHOT.baselineRuns
    .filter((a) => a.module === module)
    .map((a) => ({ ...a, ...ARM_COPY[a.arm], parity: Number(a.heldoutMatched.median) / a.heldoutTotal }));
  const predictions = EVAL_SNAPSHOT.stage2Predictions.filter((p) => p.module === module);
  const failures = EVAL_SNAPSHOT.failures.filter((f) => f.module === module);
  const mutation = EVAL_SNAPSHOT.mutationByModule.find((m) => m.module === module);
  const runs = [...c.runs].sort((a, b) => b.created_at.localeCompare(a.created_at));

  return (
    <div className="view">
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'end', gap: 24, flexWrap: 'wrap' }}>
        <div>
          <div className="t-tag">Baseline ladder · {module} · N=5 runs per arm · identical inputs</div>
          <h2 className="t-huge" style={{ margin: '10px 0 0' }}>
            Same inputs.
            <br />
            <span className="outline">Three arms.</span>
          </h2>
        </div>
        <div style={{ display: 'grid', gap: 12, justifyItems: 'end' }}>
          <div className="pill-mock pill-live" style={{ maxWidth: 360, whiteSpace: 'normal', lineHeight: 1.5, letterSpacing: '0.08em' }}>
            RECORDED RESULTS. {EVAL_SNAPSHOT.scoredRunsRecorded} scored runs, failures included. Towers show the median run on{' '}
            {arms[0].heldoutTotal} held-out inputs.
          </div>
          <div className="segments">
            {(['INTCALC', 'VALENGN'] as const).map((m) => (
              <button key={m} aria-pressed={module === m} onClick={() => setModule(m)}>
                {m}
              </button>
            ))}
          </div>
        </div>
      </div>

      <div className="towers" style={{ marginTop: 40 }} key={module}>
        {arms.map((a, i) => (
          <div key={a.arm} className={`tower ${a.arm === 'B2' ? 'b2' : ''}`}>
            <motion.div
              style={{ position: 'absolute', top: 0, left: 0, right: 0, transform: 'translateZ(40px)' }}
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              transition={{ delay: 0.8 + i * 0.2 }}
            >
              <div className="t-giant" style={{ fontSize: 'clamp(3.4rem,7vw,7.4rem)', color: a.arm === 'B2' ? 'var(--phosphor)' : undefined }}>
                <Count to={a.parity * 100} />
                <span style={{ fontSize: '0.4em' }}>%</span>
              </div>
              <div className="t-tag">
                held-out parity · {a.heldoutMatched.median} of {a.heldoutTotal}
              </div>
            </motion.div>
            <motion.div
              className="col"
              initial={{ height: 0 }}
              animate={{ height: `${a.parity * 68}%` }}
              transition={{ delay: 0.3 + i * 0.2, duration: 1.4, ease: [0.2, 0.9, 0.1, 1] }}
            >
              <div className="face front" />
              <div className="face side" />
              <div className="face topf" />
            </motion.div>
            <div style={{ paddingTop: 14, borderTop: '1px solid var(--edge-2)' }}>
              <div className="t-big" style={{ color: a.arm === 'B2' ? 'var(--phosphor)' : undefined }}>
                {a.arm} · {a.label}
              </div>
              <div className="c-ash" style={{ fontSize: 13 }}>
                {a.blurb}
              </div>
            </div>
          </div>
        ))}
      </div>

      <div className="panel corners" style={{ marginTop: 60, padding: '8px 18px 4px', overflowX: 'auto' }}>
        <table className="cmp-table">
          <thead>
            <tr>
              <th>Arm</th>
              <th>Compiled and ran (N=5)</th>
              <th>Held-out parity</th>
              <th>Wall time</th>
              <th>Tokens</th>
              <th>List-price equiv.</th>
              <th>Retries</th>
            </tr>
          </thead>
          <tbody>
            {arms.map((a) => (
              <tr key={a.arm}>
                <td className={a.arm === 'B2' ? 'c-ph' : ''} style={{ fontWeight: 600 }}>
                  {a.arm}
                </td>
                <td>
                  <span style={{ display: 'inline-flex', gap: 4, verticalAlign: 'middle' }}>
                    {Array.from({ length: a.runs }, (_, i) => (
                      <i
                        key={i}
                        title={i < a.passed ? 'compiled and ran' : 'failed'}
                        style={{
                          width: 11,
                          height: 11,
                          display: 'inline-block',
                          background: i < a.passed ? 'var(--bone)' : 'transparent',
                          border: `1px solid ${i < a.passed ? 'var(--bone)' : 'var(--sodium)'}`,
                        }}
                      />
                    ))}
                  </span>{' '}
                  <span className="c-ash">
                    {a.passed} ok · {a.runs - a.passed} failed
                  </span>
                </td>
                <td>
                  {range(a.heldoutMatched, (v) => v)} of {a.heldoutTotal}
                </td>
                <td>{range(a.wallTimeMs, (v) => formatDuration(Number(v)))}</td>
                <td>{((Number(a.promptTokens.median) + Number(a.completionTokens.median)) / 1000).toFixed(1)}k</td>
                <td>{range(a.costUsd, (v) => `$${Number(v).toFixed(3)}`)}</td>
                <td>{range(a.retryCount, (v) => v)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="t-note" style={{ maxWidth: 760 }}>
        B2 costs more tokens and usually more time. That trade is shown, not hidden: the question for a reviewer is what one
        diverging rupee costs downstream.
      </p>

      {failures.map((f) => (
        <div key={`${f.arm}${f.status}`} className="notice warn" style={{ marginBottom: 14 }}>
          <div>
            <div className="t-tag">
              {f.arm} · {f.status.replace('_', ' ')} · {f.runIds.length} of 5 runs
            </div>
            <div style={{ marginTop: 4 }}>{f.detail}</div>
          </div>
        </div>
      ))}

      <div className="two-col" style={{ marginTop: 24 }}>
        <div className="panel" style={{ padding: '14px 18px', overflowX: 'auto' }}>
          <div className="t-tag">Recorded B2 runs · rule predictions beside final parity</div>
          <table className="cmp-table">
            <thead>
              <tr>
                <th>Run</th>
                <th>Predicted</th>
                <th>Held-out</th>
                <th>Repairs</th>
                <th>Outcome</th>
              </tr>
            </thead>
            <tbody>
              {predictions.map((p) => (
                <tr key={p.runId}>
                  <td>{p.runId}</td>
                  <td>
                    {p.predicted}/{p.cases}
                  </td>
                  <td className={p.heldoutMatched === p.heldoutTotal ? 'c-ph' : 'c-so'}>
                    {p.heldoutMatched}/{p.heldoutTotal}
                  </td>
                  <td>{p.repairs}</td>
                  <td>{p.outcome.replace(/_/g, ' ')}</td>
                </tr>
              ))}
            </tbody>
          </table>
          <StatusNote feature="stage2Predictions" />
        </div>
        {mutation && (
          <div className="panel" style={{ padding: '14px 18px' }}>
            <div className="t-tag">Mutation suite · {mutation.runId}</div>
            <div style={{ display: 'flex', gap: 40, flexWrap: 'wrap', margin: '18px 0' }}>
              <div>
                <div className="t-big c-ph">
                  <Count to={mutation.cobolKilled} />/{mutation.cobolTested}
                </div>
                <div className="t-tag">COBOL mutants killed</div>
              </div>
              <div>
                <div className="t-big">
                  <Count to={mutation.javaKilled} />/{mutation.javaTested}
                </div>
                <div className="t-tag">Java mutants killed</div>
              </div>
            </div>
            <p className="c-ash" style={{ fontSize: 13 }}>
              {mutation.javaSurvived} Java mutants survived and {mutation.javaNoCoverage} were never reached, over {mutation.cases} inputs.
              Operators: {mutation.javaMutators.replace(',', ', ')}.
            </p>
            {module === 'INTCALC' && (
              <details>
                <summary className="t-tag">Which input killed each COBOL mutant</summary>
                <p className="t-mono c-ash" style={{ fontSize: 12 }}>
                  {EVAL_SNAPSHOT.mutationRun.mutants.map((m) => `${m.mutant} ${m.outcome} by ${m.killedBy}`).join(' · ')}
                </p>
              </details>
            )}
          </div>
        )}
      </div>

      <div className="panel corners" style={{ margin: '40px 0 24px', padding: '14px 18px 4px', overflowX: 'auto' }}>
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 16 }}>
          <span className="t-tag">Saved live runs · not scored, not part of the benchmark above</span>
          <button className="t-tag" style={{ minHeight: 44 }} disabled={c.runsState === 'loading'} onClick={() => void c.refreshRuns()}>
            {c.runsState === 'loading' ? 'Loading…' : '↺ Refresh'}
          </button>
        </div>
        {runs.length === 0 ? (
          <p className="c-ash">
            {c.runsState === 'loading' ? 'Loading saved runs…' : c.runsState === 'error' ? 'The saved runs could not be loaded.' : 'No live run has been saved yet.'}
          </p>
        ) : (
          <table className="cmp-table">
            <thead>
              <tr>
                <th>Run</th>
                <th>Module</th>
                <th>Arm label</th>
                <th>Status</th>
                <th>All inputs</th>
                <th>Tokens</th>
                <th>Cost</th>
                <th />
              </tr>
            </thead>
            <tbody>
              {runs.map((r) => {
                const s = parityScore(r.parity_results ?? []);
                const totals = ledgerTotals(r);
                return (
                  <tr key={r.run_id}>
                    <td className={c.run?.run_id === r.run_id ? 'c-ph' : ''}>{r.run_id.slice(0, 8)}</td>
                    <td>{r.module}</td>
                    <td>{r.baseline}</td>
                    <td>{r.status}</td>
                    <td className={s.total > 0 && s.ok === s.total ? 'c-ph' : 'c-so'}>{s.total === 0 ? 'not compared' : `${s.ok}/${s.total}`}</td>
                    <td>{(totals.tokens / 1000).toFixed(1)}k</td>
                    <td>${totals.costUsd}</td>
                    <td>
                      <button className="lineref" style={{ minHeight: 30 }} disabled={c.executing} onClick={() => onOpenRun(r)}>
                        Open →
                      </button>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        )}
        <StatusNote feature="liveBaselineArm" />
        <p className="c-ash" style={{ fontSize: 13, margin: '8px 0 14px' }}>
          Timed manual verification (n=1):{' '}
          {manualChecks.length === 0
            ? 'Not recorded'
            : manualChecks.map((m) => `${m.case_id} by ${m.reviewer} in ${m.duration_s}s (${m.matched_expected ? 'matched' : 'mismatch'})`).join(' · ')}
        </p>
      </div>
      <button className="btn" onClick={onNext}>
        Open the ledger →
      </button>
    </div>
  );
}
