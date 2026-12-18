'use client';

import { AnimatePresence, motion } from 'framer-motion';
import { useEffect, useState } from 'react';
import { EmptyCase, StatusNote } from '../bits';
import CodeEditor from '../CodeEditor';
import { Scramble } from '../fx';
import type { CaseController } from '@/hooks/useCase';
import type { ChangeReviewRequest, ChangeReviewState, ChangeUnit } from '@/lib/api-types';
import { ledgerTotals, parityScore, riskTags, shortCase, type CaseError, type SourceTarget } from '@/lib/case-data';
import { plural } from '@/lib/format';

const FLOW: ChangeReviewState[] = ['proposed', 'checked', 'edited', 'rechecked', 'accepted', 'rejected'];
const DONE: ChangeReviewState[] = ['accepted', 'rejected'];
const MIN_REASON = 8;

type Dialog = { kind: 'edit' | 'reject' | 'accept-unverified'; change: ChangeUnit } | null;
type Tone = 'ok' | 'warn' | 'bad';

const javaName = (c: ChangeUnit) => `${c.java_class || c.change_id}.java`;

function checkEdit(draft: string, original: string, requireClass: boolean): string | null {
  if (!draft.trim()) return 'The Java cannot be empty.';
  if (draft === original) return 'Change the Java before re-verifying it.';
  if (requireClass && !/\b(class|interface|enum|record)\s+[A-Za-z_][A-Za-z0-9_]*/.test(draft)) {
    return 'The Java must still declare a class.';
  }
  return null;
}

export default function Review({
  c,
  onNext,
  onSource,
}: {
  c: CaseController;
  onNext: () => void;
  onSource: (t: SourceTarget) => void;
}) {
  const { changes, facts, rules, run } = c;
  const open = changes.filter((x) => !DONE.includes(x.state));
  const [picked, setPicked] = useState<string | null>(null);
  const [flying, setFlying] = useState<{ id: string; verdict: 'accepted' | 'rejected' } | null>(null);
  const [dialog, setDialog] = useState<Dialog>(null);
  // The change whose decision the backend is still answering.
  const [sending, setSending] = useState<{ id: string; edit: boolean } | null>(null);
  const [failed, setFailed] = useState<CaseError | null>(null);

  const held = flying?.id ?? sending?.id ?? picked;
  const ordered = [...changes.filter((x) => x.change_id === held), ...open.filter((x) => x.change_id !== held)];
  const top = ordered[0];
  const locked = Boolean(flying || sending || c.executing);

  const send = async (change: ChangeUnit, payload: ChangeReviewRequest) => {
    setFailed(null);
    setDialog(null);
    setSending({ id: change.change_id, edit: payload.action === 'edit' });
    const result = await c.review(change.change_id, payload);
    if (result && 'change' in result && payload.action !== 'edit') {
      setFlying({ id: change.change_id, verdict: payload.action === 'accept' ? 'accepted' : 'rejected' });
      setTimeout(() => {
        setFlying(null);
        setPicked(null);
      }, 1250);
    }
    if (result && 'error' in result) setFailed(result.error);
    setSending(null);
  };

  const accept = (change: ChangeUnit) => {
    if (!change.evidence_valid) setDialog({ kind: 'accept-unverified', change });
    else void send(change, { action: 'accept' });
  };

  useEffect(() => {
    const k = (e: KeyboardEvent) => {
      if (dialog || !top || locked || e.ctrlKey || e.metaKey || e.altKey || e.repeat) return;
      if ((e.target as HTMLElement).closest('textarea, input, select')) return;
      if (!['a', 'e', 'r'].includes(e.key)) return;
      e.preventDefault(); // or the key lands in the dialog's text box
      if (e.key === 'a') accept(top);
      if (e.key === 'e') setDialog({ kind: 'edit', change: top });
      if (e.key === 'r') setDialog({ kind: 'reject', change: top });
    };
    window.addEventListener('keydown', k);
    return () => window.removeEventListener('keydown', k);
  });

  const evidence = (x: ChangeUnit): { label: string; value: string; tone: Tone }[] => {
    const parity = x.parity_results ?? [];
    const line = (label: string, only?: string[]) => {
      const s = parityScore(parity, only);
      return {
        label,
        value: s.total === 0 ? 'not compared' : `${s.ok} / ${s.total}`,
        tone: (s.total > 0 && s.ok === s.total ? 'ok' : 'warn') as Tone,
      };
    };
    const split = facts.heldoutCaseIds.length > 0;
    return [
      line(split ? 'Held-out parity' : 'Parity, all inputs', split ? facts.heldoutCaseIds : undefined),
      split ? line('Repair set parity', facts.repairCaseIds) : { label: 'Rules linked', value: String(x.rule_ids?.length ?? 0), tone: 'ok' },
      { label: 'Repair attempts', value: `${run?.repair_attempts ?? 0} of 3`, tone: facts.repairStatus === 'escalated' ? 'bad' : (run?.repair_attempts ?? 0) > 0 ? 'warn' : 'ok' },
      { label: 'Evidence', value: x.evidence_valid ? 'valid' : 'not valid', tone: x.evidence_valid ? 'ok' : 'bad' },
    ];
  };

  if (changes.length === 0) {
    return (
      <div className="view">
        <div className="t-tag">Per-change human review gate</div>
        <h2 className="t-huge" style={{ margin: '10px 0 28px' }}>
          Nothing <span className="outline">to vouch for</span>
        </h2>
        <EmptyCase title={run ? 'This run has no changes' : `No ${c.module} run open`}>
          {run ? 'The backend returned no change units for it.' : 'Open a saved run on Baseline, or start one on Run.'}
        </EmptyCase>
      </div>
    );
  }

  const reviewedCount = changes.filter((x) => DONE.includes(x.state)).length;

  return (
    <div className="view">
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'end', gap: 24, flexWrap: 'wrap', marginBottom: 24 }}>
        <div>
          <div className="t-tag">Per-change human review gate</div>
          <h2 className="t-huge" style={{ margin: '10px 0 0' }}>
            {top ? (
              <>
                Vouch <span className="outline">or don&apos;t</span>
              </>
            ) : (
              <>
                Deck <span className="c-ph">cleared</span>
              </>
            )}
          </h2>
        </div>
        <div style={{ textAlign: 'right' }}>
          <div className="t-huge" style={{ fontSize: 'clamp(3rem,6vw,6rem)' }}>
            <span className="c-ph">{reviewedCount}</span>
            <span className="outline">/{changes.length}</span>
          </div>
          <div className="t-tag">change units decided</div>
        </div>
      </div>

      {failed && (
        <div className="notice" role="alert">
          <div>
            <div className="t-tag">
              {failed.status > 0 ? `HTTP ${failed.status}` : 'No response'} · {failed.code}
            </div>
            <div style={{ marginTop: 4 }}>Your decision was not saved. {failed.message}</div>
          </div>
          <button className="btn ghost" onClick={() => setFailed(null)}>
            Dismiss
          </button>
        </div>
      )}

        <div style={{ display: 'flex', justifyContent: 'space-between', gap: 14, alignItems: 'center', flexWrap: 'wrap', marginBottom: 10 }}>
          <div style={{ display: 'flex', gap: 10, alignItems: 'center', flexWrap: 'wrap' }}>
            <span className="t-tag">
              {run?.accepted_change_count ?? changes.filter((x) => x.state === 'accepted').length} of {run?.total_change_count || changes.length} changes accepted
            </span>
            <span className={`flag ${(run?.human_accepted ?? (changes.length > 0 && changes.every((x) => x.state === 'accepted'))) ? 'low' : 'mid'}`}>
              {(run?.human_accepted ?? (changes.length > 0 && changes.every((x) => x.state === 'accepted')))
                ? 'Program human-accepted'
                : 'Program not yet human-accepted'}
            </span>
            {(run?.unlinked_rule_ids?.length ?? 0) > 0 && (
              <span className="flag mid">
                Unlinked rules ({run!.unlinked_rule_ids!.length}): {run!.unlinked_rule_ids!.join(', ')}
              </span>
            )}
          </div>
          {changes.length > 1 && (
            <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap' }}>
              {changes.map((u) => {
                const linesLabel = u.legacy_lines?.[0]
                  ? `${u.legacy_lines[0].file}:${Math.min(...u.legacy_lines.map((l) => l.start))}–${Math.max(...u.legacy_lines.map((l) => l.end))}`
                  : 'Unmapped';
                return (
                  <button
                    key={u.change_id}
                    type="button"
                    className={`btn ${top?.change_id === u.change_id ? 'solid' : 'ghost'}`}
                    style={{ padding: '4px 10px', fontSize: 12 }}
                    onClick={() => setPicked(u.change_id)}
                  >
                    {u.title || u.change_id} · {u.state} · {linesLabel} · {plural(u.rule_ids?.length ?? 0, 'rule')}
                  </button>
                );
              })}
            </div>
          )}
        </div>
      <div className="deck-wrap">
        <div className="deck">
          <AnimatePresence>
            {ordered
              .slice(0, 4)
              .reverse()
              .map((x) => {
                const depth = ordered.indexOf(x);
                const fly = flying?.id === x.change_id ? flying.verdict : null;
                const isRe = sending?.id === x.change_id && sending.edit;
                const linked = rules.filter((r) => x.rule_ids?.includes(r.rule_id));
                const main = (x.legacy_lines ?? []).filter((l) => l.file === x.legacy_lines?.[0]?.file);
                return (
                  <motion.article
                    key={x.change_id}
                    className="card"
                    style={{ zIndex: 10 - depth, pointerEvents: depth === 0 ? 'auto' : 'none' }}
                    initial={{ opacity: 0, y: 80, rotateX: 30 }}
                    animate={
                      fly === 'accepted'
                        ? { x: '120%', rotateZ: 14, rotateY: -30, opacity: 0, transition: { delay: 0.65, duration: 0.6, ease: [0.7, 0, 0.2, 1] } }
                        : fly === 'rejected'
                          ? { y: '110%', rotateZ: -10, rotateX: 50, opacity: 0, transition: { delay: 0.65, duration: 0.6, ease: [0.7, 0, 0.2, 1] } }
                          : {
                              opacity: depth > 2 ? 0 : 1 - depth * 0.25,
                              y: depth * -26,
                              z: depth * -90,
                              rotateX: depth * 4,
                              rotateZ: depth === 0 ? 0 : depth % 2 ? 1.6 : -1.4,
                              scale: 1 - depth * 0.04,
                              x: 0,
                              rotateY: 0,
                            }
                    }
                    exit={{ opacity: 0 }}
                    transition={{ type: 'spring', stiffness: 160, damping: 22 }}
                  >
                    <div style={{ display: 'flex', justifyContent: 'space-between', gap: 14, alignItems: 'start' }}>
                      <div>
                        <div className="t-mono c-ash" style={{ fontSize: 11 }}>
                          {x.change_id} · {plural(x.rule_ids?.length ?? 0, 'linked rule')}
                        </div>
                        <h3 className="t-big" style={{ margin: '6px 0 0', fontSize: 'clamp(1.8rem,3vw,2.8rem)' }}>
                          {x.module} translation
                        </h3>
                      </div>
                      <div style={{ textAlign: 'right', flexShrink: 0 }}>
                        {riskTags(linked)
                          .sort((a, b) => a.label.length - b.label.length)
                          .slice(0, 1)
                          .map((r) => (
                            <span key={r.label} className={`flag ${r.cls}`}>
                              {r.label}
                            </span>
                          ))}
                      </div>
                    </div>

                    <div className="state-track">
                      {FLOW.map((s) => {
                        const on = s === x.state;
                        const was = !on && FLOW.indexOf(s) < FLOW.indexOf(x.state) && s === 'proposed';
                        return (
                          <span key={s} className={on ? 'on' : was ? 'was' : ''}>
                            {s}
                          </span>
                        );
                      })}
                    </div>

                    <div style={{ display: 'flex', gap: 10, alignItems: 'center', flexWrap: 'wrap' }}>
                      {main.length > 0 && (
                        <span className="evidence-tag c-ph">
                          {main[0].file}:{Math.min(...main.map((l) => l.start))}–{Math.max(...main.map((l) => l.end))}
                        </span>
                      )}
                      <span className="c-ash">⟶</span>
                      <span className="evidence-tag c-co">
                        {javaName(x)}
                        {x.java_lines ? `:${x.java_lines.start}–${x.java_lines.end}` : ` · ${x.java_code.split('\n').length} ln`}
                      </span>
                      <span className={`flag ${x.mapping_basis === 'translator_named_paragraph' ? 'low' : 'mid'}`}>
                        {x.mapping_basis === 'translator_named_paragraph'
                          ? 'Named by the translator. We checked that this paragraph exists.'
                          : 'Unmapped'}
                      </span>
                      {(x.unresolved_paragraphs?.length ?? 0) > 0 && (
                        <span className="flag high">
                          Unknown COBOL names: {x.unresolved_paragraphs!.join(', ')}
                        </span>
                      )}
                    </div>

                    <div className="ev-grid" style={{ opacity: isRe ? 0.5 : 1 }}>
                      {evidence(x).map((e) => (
                        <div key={e.label}>
                          <span className="t-tag">{e.label}</span>
                          <b className={`tone-${e.tone}`}>{isRe ? <Scramble text={e.value} duration={2800} /> : e.value}</b>
                        </div>
                      ))}
                    </div>

                    <pre className="mini-code" style={{ margin: 0 }} tabIndex={0}>
                      {x.java_code}
                    </pre>

                    <p className="t-note" style={{ margin: 0, fontSize: 16 }}>
                      {isRe
                        ? 'Edit invalidated the old evidence. Re-running both sandboxes on the same fixtures…'
                        : x.review_reason
                          ? `Last reason: ${x.review_reason}`
                          : x.evidence_valid
                            ? 'Evidence is valid for this exact Java. Compiling is not enough; check the parity above.'
                            : 'Evidence is not valid, so accepting needs a typed reason.'}
                    </p>

                    <div className="actions">
                      <button className="act a" onClick={() => accept(x)} disabled={locked}>
                        Accept <span className="kbd">A</span>
                      </button>
                      <button className="act e" onClick={() => setDialog({ kind: 'edit', change: x })} disabled={locked}>
                        Edit <span className="kbd">E</span>
                      </button>
                      <button className="act r" onClick={() => setDialog({ kind: 'reject', change: x })} disabled={locked}>
                        Reject <span className="kbd">R</span>
                      </button>
                    </div>

                    <AnimatePresence>
                      {fly && (
                        <motion.div
                          className="stamp"
                          style={{ color: fly === 'accepted' ? 'var(--phosphor)' : 'var(--signal)' }}
                          initial={{ scale: 3.2, opacity: 0, rotate: -30 }}
                          animate={{ scale: 1, opacity: 1, rotate: -11 }}
                          transition={{ type: 'spring', stiffness: 520, damping: 18 }}
                        >
                          {fly === 'accepted' ? 'VOUCHED' : 'REJECTED'}
                        </motion.div>
                      )}
                      {isRe && (
                        <motion.div
                          className="stamp"
                          style={{ color: 'var(--cobalt)', fontSize: 52 }}
                          initial={{ opacity: 0 }}
                          animate={{ opacity: [0.3, 1, 0.3] }}
                          transition={{ repeat: Infinity, duration: 1.1 }}
                        >
                          RECHECKING
                        </motion.div>
                      )}
                    </AnimatePresence>
                  </motion.article>
                );
              })}
          </AnimatePresence>
          {!top && (
            <motion.div
              initial={{ opacity: 0, scale: 0.9 }}
              animate={{ opacity: 1, scale: 1 }}
              className="panel corners"
              style={{ position: 'absolute', inset: 0, display: 'grid', placeItems: 'center', textAlign: 'center', padding: 40 }}
            >
              <div>
                <div className="t-huge c-ph">All decided</div>
                <p className="t-note">Every change unit has a human decision on the ledger. Pick one in the queue to look at it again.</p>
                <button className="btn solid" onClick={onNext}>
                  Compare baselines →
                </button>
              </div>
            </motion.div>
          )}
        </div>

        <aside>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 6 }}>
            <span className="t-tag">Queue</span>
            <button className="t-tag" style={{ minHeight: 30 }} onClick={() => void c.reloadChanges()} disabled={c.refreshing || locked}>
              {c.refreshing ? 'Refreshing…' : '↺ Refresh'}
            </button>
          </div>
          {changes.map((x) => (
            <button
              key={x.change_id}
              className="queue-item"
              disabled={locked}
              onClick={() => setPicked(x.change_id)}
              style={{ opacity: DONE.includes(x.state) && picked !== x.change_id ? 0.55 : 1 }}
            >
              <span className={`sdot ${x.state}`} />
              <span>
                <span style={{ display: 'block', fontWeight: 600 }}>{x.module} translation</span>
                <span className="t-mono c-ash" style={{ fontSize: 10.5 }}>
                  {x.change_id}
                </span>
              </span>
              <span className="t-tag" style={{ color: x.state === 'rejected' ? 'var(--signal)' : DONE.includes(x.state) ? 'var(--phosphor)' : undefined }}>
                {x.state}
              </span>
            </button>
          ))}
          <div className="panel" style={{ padding: 16, marginTop: 20 }}>
            <div className="t-tag" style={{ marginBottom: 8 }}>
              House rules
            </div>
            <ul className="c-ash" style={{ margin: 0, paddingLeft: 16, fontSize: 13.5, display: 'grid', gap: 6 }}>
              <li>Edit invalidates evidence and re-runs verification automatically.</li>
              <li>Accepting a change without passing evidence needs a typed reason.</li>
              <li>Every decision is appended to the hash-chained ledger.</li>
            </ul>
          </div>
          <button className="btn ghost" style={{ marginTop: 18, width: '100%', justifyContent: 'space-between' }} onClick={onNext}>
            Baseline showdown <span>→</span>
          </button>
        </aside>
      </div>

      <RiskPanel c={c} change={top ?? changes[0]} onSource={onSource} />

      <AnimatePresence>
        {dialog && (
          <DialogView
            dialog={dialog}
            onClose={() => setDialog(null)}
            onReason={(reason) => void send(dialog.change, { action: dialog.kind === 'reject' ? 'reject' : 'accept', reason })}
            onSave={(code) => void send(dialog.change, { action: 'edit', edited_code: code })}
          />
        )}
      </AnimatePresence>
    </div>
  );
}

/** Risk card: what this change rests on, with every source line clickable. */
function RiskPanel({ c, change, onSource }: { c: CaseController; change: ChangeUnit; onSource: (t: SourceTarget) => void }) {
  const linked = c.rules.filter((r) => change.rule_ids?.includes(r.rule_id));
  const cases = Array.from(new Set((change.parity_results ?? []).map((p) => p.case_id)));
  const diffs = (change.parity_results ?? []).flatMap((p) => (p.diffs ?? []).map((d) => ({ ...d, caseId: p.case_id })));
  const totals = ledgerTotals(c.run);
  return (
    <section aria-label={`Risk card for ${change.change_id}`} className="two-col" style={{ marginTop: 40 }}>
      <div className="panel corners" style={{ padding: '18px 22px' }}>
        <div className="t-tag">Risk card · {change.change_id}</div>
        <table className="cmp-table" style={{ marginTop: 6 }}>
          <tbody>
            <tr>
              <td className="c-ash">Differences</td>
              <td className={diffs.length > 0 ? 'c-so' : 'c-ph'}>
                {diffs.length === 0
                  ? 'none on tested inputs'
                  : diffs.map((d, i) => (
                      <span key={i} style={{ display: 'block' }}>
                        {shortCase(d.caseId)} {d.field} ({d.kind}){' '}
                        {d.legacy_source && (
                          <button
                            className="lineref"
                            onClick={() => onSource({ file: d.legacy_source!.file, start: d.legacy_source!.line, end: d.legacy_source!.line, label: d.caseId, tone: 'error' })}
                          >
                            {d.legacy_source.file}:{d.legacy_source.line}
                          </button>
                        )}
                      </span>
                    ))}
              </td>
            </tr>
            <tr>
              <td className="c-ash">Risk flags</td>
              <td>
                {riskTags(linked).map((r) => (
                  <span key={r.label} className={`flag ${r.cls}`}>
                    {r.label}
                  </span>
                ))}
              </td>
            </tr>
            <tr>
              <td className="c-ash">Covering inputs</td>
              <td title={cases.join(', ')}>{plural(cases.length, 'case')}</td>
            </tr>
            <tr>
              <td className="c-ash">Prompt injection</td>
              <td className={c.facts.injectionFlags > 0 ? 'c-si' : undefined}>
                {c.audit ? (c.facts.injectionFlags > 0 ? `${c.facts.injectionFlags} flagged` : 'none flagged') : 'ledger not loaded'}
              </td>
            </tr>
            <tr>
              <td className="c-ash">Run cost</td>
              <td>
                {totals.tokens.toLocaleString('en-US')} tokens · ${totals.costUsd} list-price equiv.
              </td>
            </tr>
          </tbody>
        </table>
        <StatusNote feature="perChangeMutation" />
      </div>
      <div className="panel" style={{ padding: '18px 22px' }}>
        <div className="t-tag">Linked rules · click a line to see it</div>
        <div style={{ maxHeight: 340, overflowY: 'auto', marginTop: 6 }} tabIndex={0}>
          {linked.map((r) => (
            <div key={r.rule_id} className="rule-row">
              <span className="id">{r.rule_id.replace(`R-${r.module}-`, 'R·')}</span>
              <div>
                {r.statement}
                <br />
                {r.lines.map((l) => (
                  <button
                    key={`${l.file}${l.start}`}
                    className="lineref"
                    style={{ marginRight: 8, marginTop: 4 }}
                    onClick={() => onSource({ file: l.file, start: l.start, end: l.end, label: r.rule_id, tone: 'info' })}
                  >
                    {l.file}:{l.start}
                    {l.end !== l.start ? `–${l.end}` : ''}
                  </button>
                ))}
              </div>
            </div>
          ))}
          {linked.length === 0 && <p className="c-ash">No rules are linked to this change.</p>}
        </div>
      </div>
    </section>
  );
}

function DialogView({
  dialog,
  onClose,
  onReason,
  onSave,
}: {
  dialog: NonNullable<Dialog>;
  onClose: () => void;
  onReason: (r: string) => void;
  onSave: (code: string) => void;
}) {
  const [reason, setReason] = useState('');
  const [code, setCode] = useState(dialog.change.java_code);
  const [problem, setProblem] = useState<string | null>(null);
  const isEdit = dialog.kind === 'edit';

  useEffect(() => {
    const k = (e: KeyboardEvent) => {
      // Escape closes Monaco's own popups first.
      if (e.key === 'Escape' && !(e.target as HTMLElement).closest('.monaco-editor')) onClose();
    };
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
        style={{ position: 'relative', maxWidth: isEdit ? 980 : 620 }}
        role="dialog"
        aria-modal
        aria-labelledby="dialog-title"
      >
        <div style={{ padding: '18px 22px', borderBottom: '1px solid var(--edge)' }}>
          <div className="t-tag">
            {dialog.change.change_id} · {javaName(dialog.change)}
          </div>
          <div className="t-big" id="dialog-title" style={{ marginTop: 6 }}>
            {isEdit ? 'Edit translation' : dialog.kind === 'reject' ? 'Reject change' : 'Accept without passing evidence'}
          </div>
        </div>
        {isEdit ? (
          <>
            <div style={{ padding: '10px 22px', borderBottom: '1px solid var(--edge)', fontSize: 12 }} className="c-ash">
              Submitting this edit re-runs the whole program on saved fixtures. Other accepted or checked changes will become <strong>rechecked</strong> and need a fresh decision.
            </div>
            <div style={{ height: 380 }}>
              <CodeEditor value={code} language="java" onChange={setCode} />
            </div>
            <div style={{ padding: '0 22px' }}>
              {problem ? (
                <p className="c-si" role="alert">
                  {problem}
                </p>
              ) : (
                <StatusNote feature="fixtureDurability" />
              )}
            </div>
          </>
        ) : (
          <div style={{ padding: 22 }}>
            <label className="t-tag" htmlFor="reason">
              Reason · recorded on the ledger · at least {MIN_REASON} characters
            </label>
            <textarea
              id="reason"
              className="typewell"
              autoFocus
              value={reason}
              onChange={(e) => setReason(e.target.value)}
              placeholder={dialog.kind === 'reject' ? 'e.g. Java should read the day count from the convention table…' : 'e.g. Business owner confirmed half-up is intended…'}
              style={{ marginTop: 8 }}
            />
          </div>
        )}
        <div style={{ display: 'flex', justifyContent: 'space-between', gap: 12, padding: '16px 22px', borderTop: '1px solid var(--edge)' }}>
          <button className="btn ghost" onClick={onClose}>
            Cancel
          </button>
          {isEdit ? (
            <button
              className="btn solid"
              onClick={() => {
                const found = checkEdit(code, dialog.change.java_code, (dialog.change.sequence ?? 1) === 1);
                if (found) setProblem(found);
                else onSave(code);
              }}
            >
              Save &amp; re-verify →
            </button>
          ) : (
            <button
              className="btn solid"
              disabled={reason.trim().length < MIN_REASON}
              style={{
                opacity: reason.trim().length < MIN_REASON ? 0.35 : 1,
                background: dialog.kind === 'reject' ? 'var(--signal)' : undefined,
                borderColor: dialog.kind === 'reject' ? 'var(--signal)' : undefined,
              }}
              onClick={() => onReason(reason.trim())}
            >
              {dialog.kind === 'reject' ? 'Reject' : 'Accept with reason'} →
            </button>
          )}
        </div>
      </motion.div>
    </motion.div>
  );
}
