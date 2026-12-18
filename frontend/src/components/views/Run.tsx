'use client';

import { AnimatePresence, motion } from 'framer-motion';
import { useEffect, useMemo, useState } from 'react';
import ApiKeyPanel from '../ApiKeyPanel';
import { EmptyCase, StatusFlag, StatusNote } from '../bits';
import { Count, Scramble } from '../fx';
import type { CaseController } from '@/hooks/useCase';
import type { ExtractedRule, FaultMode } from '@/lib/api-types';
import { ledgerTotals, modelName, parityScore, riskTags, shortCase, type SourceTarget } from '@/lib/case-data';
import { formatDuration, plural } from '@/lib/format';

const END = 15500;
const S = [
  { from: 0, to: 4600 },
  { from: 4600, to: 10000 },
  { from: 10000, to: 15000 },
];
/** Rules shown before "show all". */
const RULE_PREVIEW = 6;

type StageState = 'wait' | 'live' | 'done';

function stageState(t: number, i: number): StageState {
  if (t >= S[i].to) return 'done';
  if (t >= S[i].from) return 'live';
  return 'wait';
}

const FAULTS: { value: FaultMode | ''; label: string }[] = [
  { value: '', label: 'No fault' },
  { value: '429x3', label: '429x3 · rate limit, three times' },
  { value: '503x1', label: '503x1 · one outage' },
  { value: 'timeout', label: 'timeout · model call times out' },
  { value: 'bad_json', label: 'bad_json · malformed model reply' },
  { value: 'prompt_injection', label: 'prompt_injection · hostile COBOL comment' },
];

export default function Run({
  c,
  played,
  onNext,
  onSource,
}: {
  c: CaseController;
  played: Set<string>;
  onNext: () => void;
  onSource: (t: SourceTarget) => void;
}) {
  const { run, rules, facts, module, executing } = c;
  const id = run?.run_id ?? null;
  // Wait for the ledger: the seals and the Stage 2 column come from it.
  const ready = run?.status === 'completed' && !executing && c.auditState !== 'loading';
  // Nothing to replay: a run that did not finish has no evidence, so no stage may look as if it ran.
  const unfinished = run && run.status !== 'completed' && !executing ? run.status ?? 'pending' : null;

  const [t, setT] = useState(id && played.has(id) ? END : 0);
  const [runKey, setRunKey] = useState(0);
  const [starting, setStarting] = useState(false);
  const [allRules, setAllRules] = useState(false);

  useEffect(() => {
    setT(id && played.has(id) ? END : 0);
    setAllRules(false);
  }, [id, played]);

  useEffect(() => {
    if (!ready || t >= END) return;
    const timer = setInterval(() => setT((x) => Math.min(END, x + 100)), 100);
    return () => clearInterval(timer);
  }, [runKey, ready, t >= END]); // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    if (id && ready && t >= END) played.add(id);
  }, [id, ready, t, played]);

  const st = [0, 1, 2].map((i): StageState => (executing ? 'live' : ready ? stageState(t, i) : 'wait'));

  const scored = facts.heldoutCaseIds.length > 0 ? facts.heldoutCaseIds : undefined;
  const heldout = parityScore(facts.parity, scored);
  const repairScore = parityScore(facts.parity, facts.repairCaseIds);
  const missedIds = new Set(facts.missed.map((m) => m.caseId));
  const cells = [
    ...facts.repairCaseIds.map((caseId) => ({ caseId, cls: missedIds.has(caseId) ? 'x' : 'r' })),
    ...facts.heldoutCaseIds.map((caseId) => ({ caseId, cls: 'h' })),
  ];
  const firstMiss = facts.missed[0];
  const repairs = run?.repair_attempts ?? 0;
  const escalated = facts.repairStatus === 'escalated';
  const shownRules = allRules ? rules : rules.slice(0, RULE_PREVIEW);

  const script = useMemo<[number, string][]>(() => {
    if (!run) return [];
    const flagged = rules.filter((r) => (r.risk_flags?.length ?? 0) > 0).length;
    const checked = rules.filter((r) => r.static_verified).length;
    const lines: [number, string][] = [
      [200, `› stage1 read ${module}.cbl and its copybooks`],
      [1300, `› ${modelName(run.token_ledger?.find((e) => e.stage === 'stage1')) ?? 'model'} extract rules`],
      [4200, `✓ ${plural(rules.length, 'rule')} · ${flagged} with risk flags · ${checked} checked against source names`],
    ];
    if (facts.injectionFlags > 0) lines.push([4400, `! prompt injection flagged ${facts.injectionFlags}×`]);
    if (facts.stage2Recorded) {
      lines.push([4900, `› stage2 inputs · repair=${facts.repairCaseIds.length} held-out=${facts.heldoutCaseIds.length}`]);
      if (facts.generatedInputs)
        lines.push([5400, `› ${facts.generatedInputs} generated inputs · ${facts.generatedOrigins.join(' + ')}`]);
      lines.push([6800, `› sandbox-cobol run ${facts.predictionCases} cases`]);
      facts.missed.forEach((m, i) =>
        lines.push([7900 + i * 80, `! ${shortCase(m.caseId)} predicted ≠ observed · ${m.field}${m.line ? ` :${m.line}` : ''}`]),
      );
      lines.push([9800, `✓ behaviour recorded · rules predicted ${facts.passedPredictions}/${facts.predictionCases}`]);
    } else {
      lines.push([4900, '! stage2 has no ledger record for this run']);
    }
    lines.push([10300, '› stage3 translate to Java, compile, compare']);
    if (repairs > 0) lines.push([11400, `${escalated ? '✕' : '›'} ${plural(repairs, 'repair attempt')} of 3 used`]);
    if (facts.repairCaseIds.length > 0)
      lines.push([13600, `${repairScore.ok === repairScore.total ? '✓' : '!'} repair set ${repairScore.ok}/${repairScore.total}`]);
    lines.push([
      14600,
      heldout.total === 0
        ? '! Java was not compared with COBOL'
        : `${heldout.ok === heldout.total ? '✓' : '!'} ${scored ? 'held-out' : 'all inputs'} ${heldout.ok}/${heldout.total} match`,
    ]);
    return lines.sort((a, b) => a[0] - b[0]);
  }, [run, rules, facts, module, repairs, escalated, repairScore.ok, repairScore.total, heldout.ok, heldout.total, scored]);

  const logs = executing ? [] : script.filter(([at]) => ready && at <= t);

  return (
    <div className="view">
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'end', gap: 24, flexWrap: 'wrap', marginBottom: 28 }}>
        <div>
          <div className="t-tag">
            Case {module}
            {id ? `-${id.slice(0, 8)}` : ''} · evidence chain
            {ready && ' · replay of saved results'}
          </div>
          <h2 className="t-huge" style={{ margin: '10px 0 0' }}>
            {!run && !executing ? (
              <>
                No chain <span className="outline">yet</span>
              </>
            ) : unfinished === 'failed' ? (
              <>
                Chain <span className="c-si">broken</span>
              </>
            ) : unfinished === 'pending' ? (
              <>
                Chain <span className="outline">not started</span>
              </>
            ) : t < END || executing ? (
              <>
                Building <span className="outline">the chain</span>
              </>
            ) : !facts.sealHash[1] ? (
              <>
                Chain <span className="c-so">not sealed</span>
              </>
            ) : (
              <>
                Chain <span className="c-ph">sealed</span>
              </>
            )}
          </h2>
        </div>
        <div style={{ display: 'flex', gap: 12, flexWrap: 'wrap' }}>
          <button className="btn ghost" onClick={() => setStarting(true)} disabled={executing}>
            + New live run
          </button>
          {run && !unfinished && (
            <>
              <button
                className="btn ghost"
                disabled={!ready}
                onClick={() => {
                  setT(0);
                  setRunKey((k) => k + 1);
                }}
              >
                ↺ Replay run
              </button>
              <button className="btn solid" onClick={onNext} disabled={!ready || t < END} style={{ opacity: !ready || t < END ? 0.35 : 1 }}>
                Inspect trace →
              </button>
            </>
          )}
        </div>
      </div>

      {!run && !executing ? (
        <EmptyCase title={c.runsState === 'loading' ? 'Looking for saved runs…' : `No saved ${module} run`}>
          {c.runsState === 'error'
            ? 'The saved runs could not be loaded.'
            : 'Start a live run to build its evidence chain. It calls Gemini and both sandboxes, and takes a minute or more.'}
          {module === 'INTCALC' && <StatusNote feature="intcalcParity" />}
        </EmptyCase>
      ) : unfinished ? (
        <EmptyCase
          title={unfinished === 'failed' ? 'This run failed' : unfinished === 'running' ? 'This run is still executing' : 'This run has not been executed'}
        >
          {unfinished === 'running' ? (
            <p>It was started elsewhere. Refresh the saved runs on the Baseline screen to see when it finishes.</p>
          ) : (
            <>
              {facts.failure && (
                <p>
                  <b className="c-si">{facts.failure.code}</b> · {facts.failure.message}
                </p>
              )}
              <p>{unfinished === 'failed' ? 'It stopped before it finished, so there is no evidence to show. ' : ''}Running it calls Gemini.</p>
              <button className="btn ghost" style={{ marginTop: 18 }} onClick={() => void c.startRun(run!.run_id)}>
                {unfinished === 'failed' ? 'Run it again' : 'Run it now'}
              </button>
            </>
          )}
        </EmptyCase>
      ) : (
        <>
          <div className="stage-grid">
            {/* ── Stage 1 ─────────────────────────────── */}
            <StageCol i={0} state={st[0]} waiting={executing} seal={facts.sealHash[1]} title="Understand" sub="Business-rule extraction from executable statements">
              {shownRules.map((r, i) => {
                if (t < 1500 + Math.min(i, RULE_PREVIEW) * 450) return null;
                return <RuleRow key={r.rule_id} rule={r} onSource={onSource} />;
              })}
              {ready && t >= 4200 && rules.length === 0 && <p className="c-ash">This run returned no rules.</p>}
              {t >= 4200 && rules.length > RULE_PREVIEW && (
                <button className="t-tag" style={{ minHeight: 44 }} onClick={() => setAllRules((a) => !a)}>
                  {allRules ? '− Show fewer' : `+ ${plural(rules.length - RULE_PREVIEW, 'more rule')}`}
                </button>
              )}
            </StageCol>

            {/* ── Stage 2 ─────────────────────────────── */}
            <StageCol i={1} state={st[1]} waiting={executing} seal={facts.sealHash[2]} title="Lock in behaviour" sub="Characterization tests against the unmodified COBOL">
              {!facts.stage2Recorded ? (
                <p className="c-ash">This run has no Stage 2 record. The COBOL comparison was off, or its ledger is not available.</p>
              ) : (
                <>
                  <div className="t-tag" style={{ display: 'flex', gap: 16, flexWrap: 'wrap' }}>
                    <span className="c-ph">■ Repair {facts.repairCaseIds.length}</span>
                    <span className="c-co">■ Held-out {facts.heldoutCaseIds.length}</span>
                    <span className="c-so">■ Missed {missedIds.size}</span>
                  </div>
                  <div className="case-grid">
                    {cells.map((cell, i) => (
                      <i key={cell.caseId} title={cell.caseId} className={t < 5200 + (i / cells.length) * 2460 ? '' : cell.cls === 'x' && t <= 7900 ? 'r' : cell.cls} />
                    ))}
                  </div>
                  <AnimatePresence>
                    {t >= 7900 && firstMiss && (
                      <motion.div
                        className="contradiction"
                        initial={{ opacity: 0, scale: 0.92, rotateX: -40 }}
                        animate={{ opacity: 1, scale: 1, rotateX: 0 }}
                        transition={{ type: 'spring', stiffness: 200, damping: 18 }}
                      >
                        <div className="t-tag c-so">
                          COBOL contradicts the rules
                          {firstMiss.file && firstMiss.line !== null && (
                            <>
                              {' · '}
                              <button
                                className="lineref"
                                onClick={() =>
                                  onSource({ file: firstMiss.file!, start: firstMiss.line!, end: firstMiss.line!, label: firstMiss.caseId, tone: 'error' })
                                }
                              >
                                {firstMiss.file}:{firstMiss.line}
                              </button>
                            </>
                          )}
                        </div>
                        <div className="vs">
                          <div>
                            <div className="c-ash">rules predicted</div>
                            <div style={{ fontSize: 14, marginTop: 4, textDecoration: 'line-through', color: 'var(--ash)' }}>{firstMiss.predicted || '(nothing)'}</div>
                          </div>
                          <div className="t-big c-so" style={{ fontSize: 30 }}>
                            ≠
                          </div>
                          <div>
                            <div className="c-ash">COBOL observed</div>
                            <div className="c-so" style={{ fontSize: 14, marginTop: 4 }}>
                              {firstMiss.actual || '(nothing)'}
                            </div>
                          </div>
                        </div>
                        <div className="t-mono c-ash" style={{ fontSize: 10.5, marginTop: 8 }}>
                          {firstMiss.caseId} · {firstMiss.field} · ground truth is what COBOL did
                        </div>
                      </motion.div>
                    )}
                  </AnimatePresence>
                  {t >= 8800 && (
                    <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }} style={{ display: 'flex', gap: 22, marginTop: 16, flexWrap: 'wrap' }}>
                      <div>
                        <div className="t-big c-ph">
                          <Count to={facts.passedPredictions} />/{facts.predictionCases}
                        </div>
                        <div className="t-tag">Predictions matched</div>
                      </div>
                      {facts.paragraphCoverage !== null && (
                        <div>
                          <div className="t-big">
                            <Count to={facts.paragraphCoverage * 100} />%
                          </div>
                          <div className="t-tag">Paragraph coverage</div>
                        </div>
                      )}
                    </motion.div>
                  )}
                </>
              )}
            </StageCol>

            {/* ── Stage 3 ─────────────────────────────── */}
            <StageCol i={2} state={st[2]} waiting={executing} seal={facts.sealHash[3]} title="Translate & compare" sub="COBOL → Java BigDecimal, semantic diff, bounded repair">
              <div className="attempts">
                {[1, 2, 3].map((n) => {
                  const shown = t >= 10600 + n * 800;
                  const used = n <= repairs;
                  const last = used && n === repairs;
                  const kept = facts.repairScores.find((r) => r.attempt === n);
                  const score = kept ? `${kept.passed}/${kept.total}` : last && repairScore.total > 0 ? `${repairScore.ok}/${repairScore.total}` : null;
                  const outcome = last && escalated ? 'escalated' : kept?.status === 'reverted_on_regression' ? 'reverted' : score ? 'repair set' : 'score not kept';
                  return (
                    <div key={n} className={shown && used ? (last && !escalated ? 'good' : 'bad') : ''}>
                      <div className="t-tag" style={{ color: 'inherit' }}>
                        Repair {n}
                      </div>
                      <div style={{ fontSize: 20, fontWeight: 600, marginTop: 4 }}>
                        {!shown ? '···' : used ? score ?? 'used' : '—'}
                      </div>
                      <div style={{ opacity: 0.7 }}>{!shown ? '' : used ? outcome : 'unused'}</div>
                    </div>
                  );
                })}
              </div>
              {t >= 14600 &&
                (heldout.total === 0 ? (
                  <p className="c-ash" style={{ marginTop: 22 }}>
                    Java was not compared with COBOL in this run, so there is no parity to report.
                  </p>
                ) : (
                  <motion.div initial={{ opacity: 0, y: 30 }} animate={{ opacity: 1, y: 0 }} style={{ marginTop: 22 }}>
                    <div className="t-tag">Observed parity · {scored ? 'held-out inputs' : 'all inputs'}</div>
                    <div className="t-huge" style={{ lineHeight: 0.85, marginTop: 6 }}>
                      <span className={heldout.ok === heldout.total ? 'c-ph' : 'c-so'}>
                        <Count to={heldout.ok} />
                      </span>
                      <span className="outline">/{heldout.total}</span>
                    </div>
                    <div className="t-note" style={{ fontSize: 17, marginTop: 6 }}>
                      {facts.diffs.length > 0
                        ? `${plural(facts.diffs.length, 'difference')} across all inputs, ${facts.diffs.filter((d) => d.legacy_source).length} traced to a COBOL line.`
                        : `No difference on any of the ${parityScore(facts.parity).total} inputs compared. A reviewer still decides.`}
                    </div>
                  </motion.div>
                ))}
            </StageCol>
          </div>

          <div className="panel" style={{ marginTop: 24, padding: '14px 18px' }}>
            <div className="t-tag" style={{ marginBottom: 6 }}>
              Run log{executing ? ' · live' : ' · replay time'}
            </div>
            <div className="term" aria-live="polite">
              {executing && <LiveLog since={c.executingSince!} module={module} />}
              {logs.map(([at, l], i) => (
                <div
                  key={i}
                  style={{ color: l.startsWith('✕') || l.startsWith('!') ? 'var(--sodium)' : l.startsWith('✓') ? 'var(--phosphor)' : undefined }}
                >
                  <span style={{ color: 'var(--dim)' }}>{(at / 1000).toFixed(1).padStart(5, '0')}s </span>
                  {l}
                </div>
              ))}
            </div>
          </div>

          {ready && t >= END && <RunDetails c={c} />}
        </>
      )}

      <FaultPanel c={c} />

      <AnimatePresence>{starting && <StartDialog c={c} onClose={() => setStarting(false)} />}</AnimatePresence>
    </div>
  );
}

function RuleRow({ rule, onSource }: { rule: ExtractedRule; onSource: (t: SourceTarget) => void }) {
  return (
    <motion.div className="rule-row" initial={{ opacity: 0, x: -20 }} animate={{ opacity: 1, x: 0 }}>
      <span className="id">{rule.rule_id.replace(`R-${rule.module}-`, 'R·')}</span>
      <div>
        <div>{rule.statement}</div>
        <div style={{ marginTop: 5 }}>
          {rule.lines.map((l) => (
            <button
              key={`${l.file}${l.start}`}
              className="lineref"
              style={{ marginRight: 8 }}
              onClick={() => onSource({ file: l.file, start: l.start, end: l.end, label: rule.rule_id, tone: 'info' })}
            >
              {l.file}:{l.start}
              {l.end !== l.start ? `–${l.end}` : ''}
            </button>
          ))}
          {riskTags([rule]).map((f) => (
            <span key={f.label} className={`flag ${f.cls}`}>
              {f.label}
            </span>
          ))}
          {!rule.static_verified && (
            <span className="flag" title="Not every name in this rule was found in the source">
              unchecked
            </span>
          )}
        </div>
        {(rule.comment_claims?.length ?? 0) > 0 && (
          <div className="c-ash" style={{ marginTop: 5, fontSize: 12 }}>
            Comment claims: {rule.comment_claims!.join('; ')}
          </div>
        )}
      </div>
    </motion.div>
  );
}

function StageCol({
  i,
  state,
  waiting,
  title,
  sub,
  seal,
  children,
}: {
  i: number;
  state: StageState;
  waiting: boolean;
  title: string;
  sub: string;
  seal: string | null;
  children: React.ReactNode;
}) {
  return (
    <motion.section
      className={`stage ${state !== 'wait' ? 'live' : ''}`}
      initial={{ opacity: 0, rotateY: -25, z: -200 }}
      animate={{ opacity: state === 'wait' ? 0.45 : 1, rotateY: 0, z: 0 }}
      transition={{ delay: i * 0.12, duration: 1, ease: [0.2, 0.9, 0.1, 1] }}
    >
      <span className="num">{i + 1}</span>
      <div className="t-tag" style={{ color: state === 'live' ? 'var(--phosphor)' : undefined }}>
        Stage {i + 1} ·{' '}
        {waiting ? '● waiting for backend' : state === 'wait' ? 'queued' : state === 'live' ? '● running' : seal ? '✓ sealed' : '✓ done'}
      </div>
      <h3 className="t-big" style={{ margin: '10px 0 4px', maxWidth: '75%' }}>
        {title}
      </h3>
      <div className="c-ash" style={{ fontSize: 13.5, marginBottom: 14, maxWidth: '80%' }}>
        {sub}
      </div>
      {state !== 'wait' && !waiting && children}
      <div className={`seal ${state === 'done' && seal ? 'locked' : ''}`}>
        <div className="t-tag" style={{ color: 'inherit', marginBottom: 4 }}>
          {state !== 'done' ? '□ Seal pending' : seal ? '■ Seal · sha256 from the ledger' : '□ No ledger event for this stage'}
        </div>
        {state === 'done' && seal ? <Scramble text={seal} duration={700} /> : state === 'live' ? <Noise /> : '—'}
      </div>
    </motion.section>
  );
}

function Noise() {
  const [s, setS] = useState('');
  useEffect(() => {
    const id = setInterval(() => {
      setS(Array.from({ length: 64 }, () => '0123456789abcdef'[Math.floor(Math.random() * 16)]).join(''));
    }, 70);
    return () => clearInterval(id);
  }, []);
  return (
    <span style={{ opacity: 0.5 }} aria-hidden>
      {s}
    </span>
  );
}

/** The backend answers once, at the end, so the only honest live reading is the elapsed time. */
function LiveLog({ since, module }: { since: number; module: string }) {
  const [now, setNow] = useState(since);
  useEffect(() => {
    const id = setInterval(() => setNow(Date.now()), 1000);
    return () => clearInterval(id);
  }, []);
  return (
    <>
      <div>› {module} run created, executing stages 1 to 3</div>
      <div>› results arrive together when the backend finishes, then play stage by stage</div>
      <div className="c-ph">● {formatDuration(Math.max(0, now - since))} elapsed</div>
    </>
  );
}

function RunDetails({ c }: { c: CaseController }) {
  const { run, facts } = c;
  if (!run) return null;
  const totals = ledgerTotals(run);
  const pct = (v: number | null) => (v === null ? 'not recorded' : `${(v * 100).toFixed(1)}%`);
  return (
    <div className="two-col" style={{ marginTop: 24 }}>
      <div className="panel corners" style={{ padding: '14px 18px', overflowX: 'auto' }}>
        <div className="t-tag">
          Token ledger · {totals.tokens.toLocaleString('en-US')} tokens · ${totals.costUsd} list-price equiv.
        </div>
        <table className="cmp-table">
          <thead>
            <tr>
              <th>Stage</th>
              <th>Model</th>
              <th>Tokens</th>
              <th>Cost</th>
              <th>Time</th>
            </tr>
          </thead>
          <tbody>
            {(run.token_ledger ?? []).map((e, i) => (
              <tr key={i}>
                <td>{e.stage}</td>
                <td className="c-ash">{modelName(e)}</td>
                <td>{e.total_tokens.toLocaleString('en-US')}</td>
                <td>${e.estimated_cost_usd}</td>
                <td>{formatDuration(e.latency_ms)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <div className="panel" style={{ padding: '14px 18px' }}>
        <div className="t-tag">Stage 2 evidence</div>
        <table className="cmp-table">
          <tbody>
            <tr>
              <td className="c-ash">COBOL statements executed</td>
              <td>{pct(facts.statementCoverage)}</td>
            </tr>
            <tr>
              <td className="c-ash">COBOL paragraphs executed</td>
              <td>{pct(facts.paragraphCoverage)}</td>
            </tr>
            <tr>
              <td className="c-ash">Generated inputs</td>
              <td>
                {facts.generatedInputs === null
                  ? 'not recorded'
                  : facts.generatedInputs === 0
                    ? 'none, fixed inputs only'
                    : `${facts.generatedInputs} (${facts.generatedOrigins.join(', ')})`}
              </td>
            </tr>
            <tr>
              <td className="c-ash">Arm label</td>
              <td>{run.baseline}</td>
            </tr>
          </tbody>
        </table>
        <StatusNote feature="stage2Predictions" />
        <button className="t-tag" style={{ minHeight: 44 }} onClick={c.closeRun}>
          ✕ Close this run
        </button>
      </div>
    </div>
  );
}

function FaultPanel({ c }: { c: CaseController }) {
  const result = c.probeResult && typeof c.probeResult === 'object' ? c.probeResult : null;
  return (
    <div className="panel" style={{ marginTop: 24, padding: '14px 18px' }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 16, flexWrap: 'wrap' }}>
        <div>
          <div className="t-tag">Fault drill</div>
          <div style={{ marginTop: 4 }}>
            Simulate a failure and watch the recovery. The probe uses a throwaway id, never this run. <StatusFlag feature="faultRecovery" />
          </div>
        </div>
        <div style={{ display: 'flex', gap: 10, flexWrap: 'wrap' }}>
          <select
            className="field"
            aria-label="Fault to simulate"
            value={c.faultMode ?? ''}
            disabled={c.executing || c.probing}
            onChange={(e) => c.setFaultMode((e.target.value || null) as FaultMode | null)}
          >
            {FAULTS.map((f) => (
              <option key={f.value} value={f.value}>
                {f.label}
              </option>
            ))}
          </select>
          <button className="btn ghost" onClick={() => void c.probe()} disabled={c.executing || c.probing}>
            {c.probing ? 'Probing…' : 'Probe recovery'}
          </button>
        </div>
      </div>
      {result && (
        <pre className="mini-code" style={{ margin: '14px 0 0' }}>
          {JSON.stringify(result, null, 2)}
        </pre>
      )}
    </div>
  );
}

function StartDialog({ c, onClose }: { c: CaseController; onClose: () => void }) {
  const { options, setOptions, module } = c;
  useEffect(() => {
    const k = (e: KeyboardEvent) => e.key === 'Escape' && onClose();
    window.addEventListener('keydown', k);
    return () => window.removeEventListener('keydown', k);
  }, [onClose]);
  return (
    <motion.div className="modal-back" initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }} onClick={onClose}>
      <motion.div
        className="modal corners"
        onClick={(e) => e.stopPropagation()}
        initial={{ rotateX: -40, y: 60, opacity: 0 }}
        animate={{ rotateX: 0, y: 0, opacity: 1 }}
        exit={{ rotateX: 30, y: 40, opacity: 0 }}
        transition={{ type: 'spring', stiffness: 220, damping: 24 }}
        style={{ position: 'relative', maxWidth: 680 }}
        role="dialog"
        aria-modal
        aria-labelledby="start-title"
      >
        <div style={{ padding: '18px 22px', borderBottom: '1px solid var(--edge)' }}>
          <div className="t-tag">Live run · calls Gemini and both sandboxes</div>
          <div className="t-big" id="start-title" style={{ marginTop: 6 }}>
            Run {module}
          </div>
        </div>
        <div style={{ padding: '4px 22px 18px', overflowY: 'auto' }}>
          {c.health?.services?.gemini === 'not_configured' && (
            <p className="c-so">
              The backend has no Gemini key, so this run will fail at Stage 1. Set GEMINI_API_KEY in .env and restart it.
            </p>
          )}
          {c.keyRequired && <ApiKeyPanel c={c} bare />}
          <label className="check">
            <input
              type="checkbox"
              checked={options.compareLegacy}
              onChange={(e) => setOptions({ ...options, compareLegacy: e.target.checked })}
            />
            <span>
              Compare with COBOL
              <br />
              <span className="c-ash" style={{ fontSize: 13 }}>
                Off means no Stage 2 and no parity result.
              </span>
            </span>
          </label>
          <label className="check">
            <input
              type="checkbox"
              checked={options.compareLegacy && options.generateStage2Inputs}
              disabled={!options.compareLegacy}
              onChange={(e) => setOptions({ ...options, generateStage2Inputs: e.target.checked })}
            />
            <span>
              Generate extra Stage 2 inputs <StatusNote feature="generatedStage2Inputs" />
            </span>
          </label>
          <label className="check">
            <input
              type="checkbox"
              checked={options.enableRepair}
              onChange={(e) => setOptions({ ...options, enableRepair: e.target.checked })}
            />
            <span>Allow up to 3 repair attempts</span>
          </label>
          <div style={{ paddingTop: 14 }}>
            <label className="t-tag" htmlFor="arm">
              Arm label
            </label>
            <br />
            <select
              id="arm"
              className="field"
              style={{ marginTop: 8 }}
              value={options.baseline}
              onChange={(e) => setOptions({ ...options, baseline: e.target.value as typeof options.baseline })}
            >
              <option value="B2">B2 · CodeVouch (live pipeline)</option>
              <option value="B1" disabled>
                B1 · Compiler feedback (benchmark CLI only)
              </option>
              <option value="B0" disabled>
                B0 · One-shot prompt (benchmark CLI only)
              </option>
            </select>
            <StatusNote feature="liveBaselineArm" />
            <StatusNote feature="vertexAi" />
          </div>
          {c.faultMode && <p className="c-so">The {c.faultMode} fault is on and will be sent with this run.</p>}
        </div>
        <div style={{ display: 'flex', justifyContent: 'space-between', gap: 12, padding: '16px 22px', borderTop: '1px solid var(--edge)' }}>
          <button className="btn ghost" onClick={onClose}>
            Cancel
          </button>
          <button
            className="btn solid"
            disabled={c.executing || (c.keyRequired && !c.apiKey)}
            onClick={() => {
              onClose();
              void c.startRun();
            }}
          >
            Start run →
          </button>
        </div>
      </motion.div>
    </motion.div>
  );
}
