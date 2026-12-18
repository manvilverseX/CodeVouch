'use client';

import { AnimatePresence, motion } from 'framer-motion';
import { useEffect, useState } from 'react';
import { Count, Scramble } from '../fx';
import { CONTRADICTION, RULES, fakeHash } from '@/lib/mock';
import type { Module } from '@/lib/types';

const END = 15500;
const S = [
  { from: 0, to: 4600 },
  { from: 4600, to: 10000 },
  { from: 10000, to: 15000 },
];

const LOGS: [number, string][] = [
  [200, '› stage1 parse INTCALC.cbl (614 ln) + ACCTREC.cpy'],
  [700, '› comments tagged as claims · 41 comment lines'],
  [1300, '› gemini extract rules · temperature=0 seed=7'],
  [4200, '✓ 6 rules · 4 risk flags · lines verified'],
  [4900, '› stage2 boundary generator · PIC S9(13)V99'],
  [5600, '› split repair=64 held-out=24 (split.json frozen)'],
  [6800, '› sandbox-cobol run 88 cases · AS_OF_DATE=20261212'],
  [7900, '! predicted ≠ observed on .xx5 probe'],
  [8800, '› mutants 18 seeded · 18 killed'],
  [9800, '✓ behaviour locked · 88 characterization tests'],
  [10300, '› stage3 translate → com.codevouch.gen.intcalc'],
  [11400, '✕ attempt 1 · repair 61/64 · rounding at :571'],
  [12600, '› repair attempt 2 · HALF_EVEN → HALF_UP'],
  [13600, '✓ attempt 2 · repair 64/64'],
  [14600, '› held-out scoring · 23/24 records match'],
];

function stageState(t: number, i: number) {
  if (t >= S[i].to) return 'done';
  if (t >= S[i].from) return 'live';
  return 'wait';
}

export default function Pipeline({
  module,
  stagesDone,
  setStagesDone,
  onNext,
}: {
  module: Module;
  stagesDone: number;
  setStagesDone: (n: number) => void;
  onNext: () => void;
}) {
  const [t, setT] = useState(stagesDone >= 3 ? END : 0);
  const [runKey, setRunKey] = useState(0);

  useEffect(() => {
    if (t >= END) return;
    const id = setInterval(() => setT((x) => Math.min(END, x + 100)), 100);
    return () => clearInterval(id);
  }, [runKey, t >= END]); // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    const done = S.filter((s) => t >= s.to).length;
    if (done > stagesDone) setStagesDone(done);
  }, [t, stagesDone, setStagesDone]);

  const st = [0, 1, 2].map((i) => stageState(t, i));
  const logs = LOGS.filter(([at]) => at <= t);

  return (
    <div className="view">
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'end', gap: 24, flexWrap: 'wrap', marginBottom: 28 }}>
        <div>
          <div className="t-tag">Case {module}-0047 · evidence chain</div>
          <h2 className="t-huge" style={{ margin: '10px 0 0' }}>
            {t < END ? (
              <>
                Building <span className="outline">the chain</span>
              </>
            ) : (
              <>
                Chain <span className="c-ph">sealed</span>
              </>
            )}
          </h2>
        </div>
        <div style={{ display: 'flex', gap: 12 }}>
          <button
            className="btn ghost"
            onClick={() => {
              setT(0);
              setRunKey((k) => k + 1);
            }}
          >
            ↺ Replay run
          </button>
          <button className="btn solid" onClick={onNext} disabled={t < END} style={{ opacity: t < END ? 0.35 : 1 }}>
            Inspect trace →
          </button>
        </div>
      </div>

      <div className="stage-grid">
        {/* ── Stage 1 ─────────────────────────────── */}
        <StageCol i={0} state={st[0]} title="Understand" sub="Business-rule extraction from executable statements">
          {RULES.map((r, i) => {
            const at = 1500 + i * 450;
            if (t < at) return null;
            return (
              <motion.div key={r.id} className="rule-row" initial={{ opacity: 0, x: -20 }} animate={{ opacity: 1, x: 0 }}>
                <span className="id">{r.id.replace('R-INTCALC-', 'R·')}</span>
                <div>
                  <div>{r.statement}</div>
                  <div style={{ marginTop: 5 }}>
                    <span className="lineref">
                      {r.lines.file}:{r.lines.start}
                      {r.lines.end !== r.lines.start ? `–${r.lines.end}` : ''}
                    </span>{' '}
                    {r.risk.map((f) => (
                      <span key={f} className={`flag ${f}`}>
                        {f === 'comment-contradiction' ? 'comment ≠ code' : f}
                      </span>
                    ))}
                  </div>
                </div>
              </motion.div>
            );
          })}
        </StageCol>

        {/* ── Stage 2 ─────────────────────────────── */}
        <StageCol i={1} state={st[1]} title="Lock in behaviour" sub="Characterization tests against the unmodified COBOL">
          <div className="t-tag" style={{ display: 'flex', gap: 16 }}>
            <span className="c-ph">■ Repair 64</span>
            <span className="c-co">■ Held-out 24</span>
          </div>
          <div className="case-grid">
            {Array.from({ length: 88 }, (_, i) => {
              const at = 5200 + i * 28;
              const cls = t < at ? '' : i === 47 && t > 7900 ? 'x' : i < 64 ? 'r' : 'h';
              return <i key={i} className={cls} />;
            })}
          </div>
          <AnimatePresence>
            {t >= 7900 && (
              <motion.div
                className="contradiction"
                initial={{ opacity: 0, scale: 0.92, rotateX: -40 }}
                animate={{ opacity: 1, scale: 1, rotateX: 0 }}
                transition={{ type: 'spring', stiffness: 200, damping: 18 }}
              >
                <div className="t-tag c-so">Comment contradicts code · INTCALC.cbl:355–357</div>
                <div className="vs">
                  <div>
                    <div className="c-ash">comment claims</div>
                    <div style={{ textDecoration: 'line-through', color: 'var(--ash)' }}>half to even</div>
                    <div style={{ fontSize: 15, marginTop: 4 }}>{CONTRADICTION.probe.comment}</div>
                  </div>
                  <div className="t-big c-so" style={{ fontSize: 30 }}>
                    ≠
                  </div>
                  <div>
                    <div className="c-ash">COBOL observed</div>
                    <div className="c-so">half away from 0</div>
                    <div style={{ fontSize: 15, marginTop: 4 }}>{CONTRADICTION.probe.cobol}</div>
                  </div>
                </div>
                <div className="t-mono c-ash" style={{ fontSize: 10.5, marginTop: 8 }}>
                  probe input {CONTRADICTION.probe.input} · ground truth labelled from code
                </div>
              </motion.div>
            )}
          </AnimatePresence>
          {t >= 8800 && (
            <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }} style={{ display: 'flex', gap: 22, marginTop: 16 }}>
              <div>
                <div className="t-big c-ph">
                  <Count to={18} />
                  /18
                </div>
                <div className="t-tag">Mutants killed</div>
              </div>
              <div>
                <div className="t-big">
                  <Count to={94} />%
                </div>
                <div className="t-tag">Paragraph coverage</div>
              </div>
            </motion.div>
          )}
        </StageCol>

        {/* ── Stage 3 ─────────────────────────────── */}
        <StageCol i={2} state={st[2]} title="Translate & compare" sub="COBOL → Java BigDecimal, semantic diff, bounded repair">
          <div className="attempts">
            {[
              { at: 11400, cls: 'bad', l: 'Attempt 1', v: '61/64', d: 'HALF_EVEN' },
              { at: 13600, cls: 'good', l: 'Attempt 2', v: '64/64', d: 'HALF_UP' },
              { at: 99999, cls: '', l: 'Attempt 3', v: '—', d: 'unused' },
            ].map((a) => (
              <div key={a.l} className={t >= a.at ? a.cls : ''}>
                <div className="t-tag" style={{ color: 'inherit' }}>
                  {a.l}
                </div>
                <div style={{ fontSize: 20, fontWeight: 600, marginTop: 4 }}>{t >= a.at ? a.v : '···'}</div>
                <div style={{ opacity: 0.7 }}>{t >= a.at ? a.d : ''}</div>
              </div>
            ))}
          </div>
          {t >= 14600 && (
            <motion.div initial={{ opacity: 0, y: 30 }} animate={{ opacity: 1, y: 0 }} style={{ marginTop: 22 }}>
              <div className="t-tag">Observed parity · held-out records</div>
              <div className="t-huge" style={{ lineHeight: 0.85, marginTop: 6 }}>
                <span className="c-ph">
                  <Count to={23} />
                </span>
                <span className="outline">/24</span>
              </div>
              <div className="t-note" style={{ fontSize: 17, marginTop: 6 }}>
                Observed parity on 24 held-out inputs. One record still diverges; it goes to the reviewer with its line.
              </div>
            </motion.div>
          )}
        </StageCol>
      </div>

      <div className="panel" style={{ marginTop: 24, padding: '14px 18px' }}>
        <div className="t-tag" style={{ marginBottom: 6 }}>
          Run log
        </div>
        <div className="term">
          {logs.map(([at, l]) => (
            <div
              key={at}
              style={{ color: l.startsWith('✕') || l.startsWith('!') ? 'var(--sodium)' : l.startsWith('✓') ? 'var(--phosphor)' : undefined }}
            >
              <span style={{ color: 'var(--dim)' }}>{(at / 1000).toFixed(1).padStart(5, '0')}s </span>
              {l}
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}

function StageCol({
  i,
  state,
  title,
  sub,
  children,
}: {
  i: number;
  state: 'wait' | 'live' | 'done';
  title: string;
  sub: string;
  children: React.ReactNode;
}) {
  const hash = fakeHash(`stage-${i}-INTCALC-0047`);
  return (
    <motion.section
      className={`stage ${state !== 'wait' ? 'live' : ''}`}
      initial={{ opacity: 0, rotateY: -25, z: -200 }}
      animate={{ opacity: state === 'wait' ? 0.45 : 1, rotateY: 0, z: 0 }}
      transition={{ delay: i * 0.12, duration: 1, ease: [0.2, 0.9, 0.1, 1] }}
    >
      <span className="num">{i + 1}</span>
      <div className="t-tag" style={{ color: state === 'live' ? 'var(--phosphor)' : undefined }}>
        Stage {i + 1} · {state === 'wait' ? 'queued' : state === 'live' ? '● running' : '✓ sealed'}
      </div>
      <h3 className="t-big" style={{ margin: '10px 0 4px', maxWidth: '75%' }}>
        {title}
      </h3>
      <div className="c-ash" style={{ fontSize: 13.5, marginBottom: 14, maxWidth: '80%' }}>
        {sub}
      </div>
      {state !== 'wait' && children}
      <div className={`seal ${state === 'done' ? 'locked' : ''}`}>
        <div className="t-tag" style={{ color: 'inherit', marginBottom: 4 }}>
          {state === 'done' ? '■ Seal · sha256' : '□ Seal pending'}
        </div>
        {state === 'done' ? <Scramble text={hash} duration={700} /> : state === 'live' ? <Noise /> : '—'}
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
  return <span style={{ opacity: 0.5 }}>{s}</span>;
}
