'use client';

import { motion } from 'framer-motion';
import { RiseLines, Scramble, Tilt } from '../fx';
import type { Module } from '@/lib/types';

const MODULES: { id: Module; lines: number; kind: string; mines: string[] }[] = [
  { id: 'INTCALC', lines: 614, kind: 'Batch · interest accrual', mines: ['COMP-3', 'Hidden clock', 'Comment ≠ code'] },
  { id: 'VALENGN', lines: 447, kind: 'Callable · validation engine', mines: ['LINKAGE', 'X(80) payload', 'stdout'] },
];

const LANDMINES = [
  'ROUNDED is not HALF_EVEN',
  'ACT/360 · ACT/365 · 30/360',
  'S9(13)V99 COMP-3',
  'FUNCTION CURRENT-DATE',
  '₹10.50 vs ₹10.49',
  'Comments are claims, not ground truth',
  'Compilation is not correctness',
];

export default function Landing({
  module,
  setModule,
  onOpen,
}: {
  module: Module;
  setModule: (m: Module) => void;
  onOpen: () => void;
}) {
  return (
    <div className="view" style={{ paddingBottom: 0 }}>
      <section className="hero">
        <div>
          <motion.div
            className="t-tag"
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            transition={{ delay: 0.2 }}
            style={{ display: 'flex', gap: 18, marginBottom: 28, flexWrap: 'wrap' }}
          >
            <span className="c-ph">● Evidence chain online</span>
            <span>COBOL → Java BigDecimal</span>
            <span>Per-change human review</span>
          </motion.div>

          <h1 className="t-giant" style={{ margin: 0, position: 'relative' }}>
            <RiseLines
              lines={[
                <>Every line</>,
                <span key="o" className="outline">
                  accounted
                </span>,
                <>
                  for<span className="c-ph">.</span>
                </>,
              ]}
            />
            <motion.span
              className="t-note"
              initial={{ opacity: 0, x: 40 }}
              animate={{ opacity: 1, x: 0 }}
              transition={{ delay: 1.1, duration: 1 }}
              style={{
                position: 'absolute',
                right: '4%',
                bottom: '18%',
                maxWidth: 300,
                fontSize: 'clamp(1.2rem,2vw,1.9rem)',
                textTransform: 'none',
                letterSpacing: 0,
                color: 'var(--bone)',
                transform: 'rotate(-3deg)',
              }}
            >
              — because a translation that compiles can still move a rupee.
            </motion.span>
          </h1>
        </div>

        <div className="hero-sub">
          <motion.p
            className="t-note"
            style={{ margin: 0, maxWidth: 520 }}
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ delay: 0.9 }}
          >
            CodeVouch reads legacy COBOL, locks in how it <em>actually</em> behaves, translates it, and shows a
            reviewer every diverging record down to its 1-based source line, before anyone signs off.
          </motion.p>

          <div>
            <div className="t-tag" style={{ marginBottom: 10 }}>
              Choose the module under examination
            </div>
            <div className="module-pick">
              {MODULES.map((m, i) => (
                <Tilt key={m.id}>
                  <motion.button
                    className={`module-card ${module === m.id ? 'sel' : ''}`}
                    onClick={() => setModule(m.id)}
                    initial={{ opacity: 0, y: 30 }}
                    animate={{ opacity: 1, y: 0 }}
                    transition={{ delay: 1 + i * 0.1 }}
                    style={{ width: '100%' }}
                  >
                    <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'baseline' }}>
                      <span className="nm">{m.id}</span>
                      <span className="t-mono c-ash" style={{ fontSize: 11 }}>
                        {m.lines} ln
                      </span>
                    </div>
                    <div className="t-tag" style={{ margin: '6px 0 10px' }}>
                      {m.kind}
                    </div>
                    <div>
                      {m.mines.map((x) => (
                        <span key={x} className="flag" style={{ display: 'inline-block', marginBottom: 4 }}>
                          {x}
                        </span>
                      ))}
                    </div>
                  </motion.button>
                </Tilt>
              ))}
            </div>
          </div>

          <motion.div initial={{ opacity: 0, scale: 0.9 }} animate={{ opacity: 1, scale: 1 }} transition={{ delay: 1.3 }}>
            <button className="btn solid" onClick={onOpen} style={{ padding: '26px 34px', fontSize: 14 }}>
              Open case
              <span style={{ fontSize: 22, lineHeight: 0 }}>→</span>
            </button>
            <div className="t-tag" style={{ marginTop: 10, textAlign: 'right' }}>
              <Scramble text={`case ${module}-0047`} delay={1500} />
            </div>
          </motion.div>
        </div>
      </section>

      <div className="marquee" style={{ marginTop: 40, marginInline: 'calc(-1 * clamp(24px, 4vw, 56px))' }}>
        <div className="marquee-track">
          {[...LANDMINES, ...LANDMINES].map((l, i) => (
            <span key={i} className="t-big" style={{ fontSize: 'clamp(1.4rem,2.2vw,2.2rem)', display: 'flex', gap: 48 }}>
              <span className={i % 3 === 1 ? 'outline' : i % 3 === 2 ? 'c-so' : ''}>{l}</span>
              <span className="c-ph">✕</span>
            </span>
          ))}
        </div>
      </div>

      <div className="stat-row">
        {[
          { n: '3', l: 'Stages in the evidence chain', s: 'Understand · Lock in · Translate' },
          { n: '≤3', l: 'Repair attempts per issue', s: 'Repair set only · reverts on regression' },
          { n: 'B0·B1·B2', l: 'Fair baseline ladder', s: 'Same inputs, same retry budget' },
          { n: '1:1', l: 'Line-level traceability', s: '1-based physical lines, static + runtime' },
        ].map((s, i) => (
          <motion.div key={s.l} initial={{ opacity: 0, y: 30 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: 1.4 + i * 0.08 }}>
            <div className="n breathe">{s.n}</div>
            <div style={{ fontWeight: 600, marginTop: 8 }}>{s.l}</div>
            <div className="t-tag" style={{ marginTop: 4, letterSpacing: '0.1em' }}>
              {s.s}
            </div>
          </motion.div>
        ))}
      </div>
    </div>
  );
}
