'use client';

import dynamic from 'next/dynamic';
import { AnimatePresence, motion } from 'framer-motion';
import { useEffect, useState } from 'react';
import { Scramble } from '../fx';
import type { ChangeUnit, ReviewState } from '@/lib/types';

// Monaco stays client-only (ssr: false), same as the real frontend's Phase 1 rule.
const Monaco = dynamic(() => import('@monaco-editor/react'), {
  ssr: false,
  loading: () => <div className="t-tag" style={{ padding: 20 }}>Loading editor…</div>,
});

const FLOW: ReviewState[] = ['proposed', 'checked', 'edited', 'rechecked', 'accepted', 'rejected'];
const DONE: ReviewState[] = ['accepted', 'rejected'];

type Dialog = { kind: 'edit' | 'reject' | 'accept-unverified'; change: ChangeUnit } | null;

export default function Review({
  changes,
  review,
  onNext,
}: {
  changes: ChangeUnit[];
  review: (id: string, s: ReviewState, detail: string, java?: string) => void;
  onNext: () => void;
}) {
  const open = changes.filter((c) => !DONE.includes(c.state));
  const [focusId, setFocusId] = useState<string | null>(open[0]?.id ?? null);
  const [flying, setFlying] = useState<{ id: string; verdict: 'accepted' | 'rejected' } | null>(null);
  const [dialog, setDialog] = useState<Dialog>(null);
  const [rechecking, setRechecking] = useState<string | null>(null);

  const ordered = [
    ...changes.filter((c) => c.id === focusId && !DONE.includes(c.state)),
    ...open.filter((c) => c.id !== focusId),
  ];
  const top = ordered[0];
  const unverified = (c: ChangeUnit) => c.state === 'proposed' || c.evidence.some((e) => e.tone === 'bad');

  const decide = (c: ChangeUnit, verdict: 'accepted' | 'rejected', detail: string) => {
    setFlying({ id: c.id, verdict });
    setTimeout(() => {
      review(c.id, verdict, detail);
      setFlying(null);
      const next = open.find((o) => o.id !== c.id);
      setFocusId(next?.id ?? null);
    }, 1250);
  };

  const accept = (c: ChangeUnit) => {
    if (unverified(c)) setDialog({ kind: 'accept-unverified', change: c });
    else decide(c, 'accepted', c.title);
  };

  const saveEdit = (c: ChangeUnit, code: string) => {
    setDialog(null);
    review(c.id, 'edited', 'edit invalidated old evidence', code);
    setRechecking(c.id);
    setTimeout(() => {
      review(c.id, 'rechecked', 'held-out 24/24 · repair 64/64');
      setRechecking(null);
    }, 3200);
  };

  useEffect(() => {
    const k = (e: KeyboardEvent) => {
      if (dialog || !top || flying || rechecking) return;
      if ((e.target as HTMLElement).closest('textarea, input')) return;
      if (e.key === 'a') accept(top);
      if (e.key === 'e') setDialog({ kind: 'edit', change: top });
      if (e.key === 'r') setDialog({ kind: 'reject', change: top });
    };
    window.addEventListener('keydown', k);
    return () => window.removeEventListener('keydown', k);
  });

  const reviewedCount = changes.filter((c) => DONE.includes(c.state)).length;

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

      <div className="deck-wrap">
        <div className="deck">
          <AnimatePresence>
            {ordered
              .slice(0, 4)
              .reverse()
              .map((c) => {
                const depth = ordered.indexOf(c);
                const fly = flying?.id === c.id ? flying.verdict : null;
                const isRe = rechecking === c.id;
                return (
                  <motion.article
                    key={c.id}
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
                          {c.id} · {c.paragraph}
                        </div>
                        <h3 className="t-big" style={{ margin: '6px 0 0', fontSize: 'clamp(1.8rem,3vw,2.8rem)' }}>
                          {c.title}
                        </h3>
                      </div>
                      <div style={{ textAlign: 'right' }}>
                        {c.risk.map((r) => (
                          <span key={r} className={`flag ${r}`}>
                            {r === 'comment-contradiction' ? 'comment ≠ code' : r}
                          </span>
                        ))}
                      </div>
                    </div>

                    <div className="state-track">
                      {FLOW.map((s) => {
                        const idx = FLOW.indexOf(c.state);
                        const on = s === c.state;
                        const was = !on && FLOW.indexOf(s) < idx && s !== 'rejected';
                        return (
                          <span key={s} className={on ? 'on' : was ? 'was' : ''}>
                            {s}
                          </span>
                        );
                      })}
                    </div>

                    <div style={{ display: 'flex', gap: 10, alignItems: 'center', flexWrap: 'wrap' }}>
                      <span className="evidence-tag c-ph">
                        {c.cobol.file}:{c.cobol.line}–{c.cobol.end}
                      </span>
                      <span className="c-ash">⟶</span>
                      <span className="evidence-tag c-co">
                        {c.java.file}:{c.java.start}–{c.java.end}
                      </span>
                    </div>

                    <div className="ev-grid" style={{ opacity: isRe ? 0.5 : 1 }}>
                      {(c.state === 'rechecked'
                        ? [
                            { label: 'Held-out parity', value: '24 / 24', tone: 'ok' as const },
                            { label: 'Repair set parity', value: '64 / 64', tone: 'ok' as const },
                            { label: 'Evidence', value: 'regenerated after edit', tone: 'ok' as const },
                            { label: 'Trace lines hit', value: 'all', tone: 'ok' as const },
                          ]
                        : c.evidence
                      ).map((e) => (
                        <div key={e.label}>
                          <span className="t-tag">{e.label}</span>
                          <b className={`tone-${e.tone}`}>{isRe ? <Scramble text={e.value} duration={2800} /> : e.value}</b>
                        </div>
                      ))}
                    </div>

                    <pre className="mini-code" style={{ margin: 0 }}>
                      {c.javaSnippet}
                    </pre>

                    <p className="t-note" style={{ margin: 0, fontSize: 16 }}>
                      {isRe ? 'Edit invalidated the old evidence. Re-running both sandboxes on the same fixtures…' : c.note}
                    </p>

                    <div className="actions">
                      <button className="act a" onClick={() => accept(c)} disabled={!!flying || isRe}>
                        Accept <span className="kbd">A</span>
                      </button>
                      <button className="act e" onClick={() => setDialog({ kind: 'edit', change: c })} disabled={!!flying || isRe}>
                        Edit <span className="kbd">E</span>
                      </button>
                      <button className="act r" onClick={() => setDialog({ kind: 'reject', change: c })} disabled={!!flying || isRe}>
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
                <p className="t-note">Every change unit has a human decision on the ledger.</p>
                <button className="btn solid" onClick={onNext}>
                  Compare baselines →
                </button>
              </div>
            </motion.div>
          )}
        </div>

        <aside>
          <div className="t-tag" style={{ marginBottom: 6 }}>
            Queue
          </div>
          {changes.map((c) => (
            <button
              key={c.id}
              className="queue-item"
              onClick={() => !DONE.includes(c.state) && setFocusId(c.id)}
              style={{ opacity: DONE.includes(c.state) ? 0.55 : 1 }}
            >
              <span className={`sdot ${c.state}`} />
              <span>
                <span style={{ display: 'block', fontWeight: 600 }}>{c.title}</span>
                <span className="t-mono c-ash" style={{ fontSize: 10.5 }}>
                  {c.id} · :{c.cobol.line}
                </span>
              </span>
              <span className="t-tag" style={{ color: c.state === 'rejected' ? 'var(--signal)' : DONE.includes(c.state) ? 'var(--phosphor)' : undefined }}>
                {c.state}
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

      <AnimatePresence>
        {dialog && (
          <DialogView
            dialog={dialog}
            onClose={() => setDialog(null)}
            onReason={(reason) => {
              const c = dialog.change;
              setDialog(null);
              decide(c, dialog.kind === 'reject' ? 'rejected' : 'accepted', dialog.kind === 'reject' ? `reason: ${reason}` : `unverified, reason: ${reason}`);
            }}
            onSave={(code) => saveEdit(dialog.change, code)}
          />
        )}
      </AnimatePresence>
    </div>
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
  const [code, setCode] = useState(dialog.change.javaSnippet);
  const isEdit = dialog.kind === 'edit';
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
      >
        <div style={{ padding: '18px 22px', borderBottom: '1px solid var(--edge)' }}>
          <div className="t-tag">
            {dialog.change.id} · {dialog.change.java.file}:{dialog.change.java.start}
          </div>
          <div className="t-big" style={{ marginTop: 6 }}>
            {isEdit ? 'Edit translation' : dialog.kind === 'reject' ? 'Reject change' : 'Accept without passing evidence'}
          </div>
        </div>
        {isEdit ? (
          <div style={{ height: 380 }}>
            <Monaco
              height="100%"
              defaultLanguage="java"
              value={code}
              onChange={(v) => setCode(v ?? '')}
              theme="custody"
              beforeMount={(m) => {
                m.editor.defineTheme('custody', {
                  base: 'vs-dark',
                  inherit: true,
                  rules: [
                    { token: 'keyword', foreground: '6f8bff' },
                    { token: 'comment', foreground: '6f7a70', fontStyle: 'italic' },
                    { token: 'number', foreground: '8cffa8' },
                  ],
                  colors: { 'editor.background': '#07080a', 'editorLineNumber.foreground': '#4b5058' },
                });
              }}
              options={{ fontFamily: 'IBM Plex Mono, monospace', fontSize: 13, minimap: { enabled: false }, scrollBeyondLastLine: false, padding: { top: 14 } }}
            />
          </div>
        ) : (
          <div style={{ padding: 22 }}>
            <label className="t-tag" htmlFor="reason">
              Reason · recorded on the ledger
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
            <button className="btn solid" onClick={() => onSave(code)}>
              Save &amp; re-verify →
            </button>
          ) : (
            <button
              className="btn solid"
              disabled={reason.trim().length < 8}
              style={{
                opacity: reason.trim().length < 8 ? 0.35 : 1,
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
