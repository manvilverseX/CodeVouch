'use client';

import { AnimatePresence, motion } from 'framer-motion';
import { Fragment, useCallback, useEffect, useLayoutEffect, useRef, useState } from 'react';
import { SplitFlap } from '../fx';
import { ACCRUAL_THREADS, COBOL_ACCRUAL, JAVA_ACCRUAL, JAVA_ACCRUAL_REPAIRED, PARITY, UNROUNDED } from '@/lib/mock';
import type { CodeLine, Diff } from '@/lib/types';

const COBOL_KW = /\b(MOVE|COMPUTE|ROUNDED|IF|ELSE|END-IF|ADD|TO|AND|ZEROS|PERFORM|VARYING|UNTIL)\b/g;
const JAVA_KW = /\b(BigDecimal|RoundingMode|HALF_EVEN|HALF_UP|if|else|int|return|new)\b/g;

function hl(text: string, re: RegExp, cls: string) {
  const parts: React.ReactNode[] = [];
  let last = 0;
  text.replace(re, (m, _g, off: number) => {
    parts.push(text.slice(last, off));
    parts.push(
      <span key={off} className={m === 'HALF_EVEN' ? 'c-so' : m === 'HALF_UP' ? 'c-ph' : cls}>
        {m}
      </span>,
    );
    last = off + m.length;
    return m;
  });
  parts.push(text.slice(last));
  return parts;
}

type Path = { d: string; status: string; cobol: number; java: number };

export default function Evidence({ onNext }: { onNext: () => void }) {
  const [attempt, setAttempt] = useState<1 | 2>(1);
  const [flat, setFlat] = useState(false);
  const [hover, setHover] = useState<number | null>(null);
  const [sel, setSel] = useState<Diff>(PARITY.diffs[0]);
  const stage = useRef<HTMLDivElement>(null);
  const cobolRefs = useRef<Record<number, HTMLDivElement | null>>({});
  const javaRefs = useRef<Record<number, HTMLDivElement | null>>({});
  const [paths, setPaths] = useState<Path[]>([]);

  const java = attempt === 1 ? JAVA_ACCRUAL : JAVA_ACCRUAL_REPAIRED;
  const threads = ACCRUAL_THREADS.map((t) => (t.status === 'mismatch' && attempt === 2 ? { ...t, status: 'repaired' as const } : t));

  const measure = useCallback(() => {
    const root = stage.current?.getBoundingClientRect();
    if (!root) return;
    const out: Path[] = [];
    for (const t of threads) {
      const a = cobolRefs.current[t.cobol]?.getBoundingClientRect();
      const b = javaRefs.current[t.java]?.getBoundingClientRect();
      if (!a || !b) continue;
      const x1 = a.right - root.left;
      const y1 = a.top + a.height / 2 - root.top;
      const x2 = b.left - root.left;
      const y2 = b.top + b.height / 2 - root.top;
      const mx = (x1 + x2) / 2;
      out.push({ d: `M${x1},${y1} C${mx},${y1} ${mx},${y2} ${x2},${y2}`, status: t.status, cobol: t.cobol, java: t.java });
    }
    setPaths(out);
  }, [attempt]); // eslint-disable-line react-hooks/exhaustive-deps

  // track threads through the 3D slab transitions
  useLayoutEffect(() => {
    let raf = 0;
    const until = performance.now() + 1600;
    const loop = () => {
      measure();
      if (performance.now() < until) raf = requestAnimationFrame(loop);
    };
    raf = requestAnimationFrame(loop);
    return () => cancelAnimationFrame(raf);
  }, [measure, flat]);

  useEffect(() => {
    const ro = new ResizeObserver(() => measure());
    if (stage.current) ro.observe(stage.current);
    window.addEventListener('scroll', measure, { passive: true });
    return () => {
      ro.disconnect();
      window.removeEventListener('scroll', measure);
    };
  }, [measure]);

  const linkedJava = hover != null ? threads.find((t) => t.cobol === hover)?.java : undefined;
  const mismatch = threads.find((t) => t.status === 'mismatch');
  const diffs: (Diff & { now: 'match' | 'mismatch' })[] = PARITY.diffs.map((d) => ({
    ...d,
    candidate: attempt === 2 && d.kind === 'rounding' ? d.legacy : d.candidate,
    now: attempt === 2 && d.kind === 'rounding' ? 'match' : 'mismatch',
  }));
  const selNow = diffs.find((d) => d.record === sel.record)!;

  return (
    <div className="view">
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'end', gap: 24, flexWrap: 'wrap' }}>
        <div>
          <div className="t-tag">
            Case INTCALC-0047 · channel INTEREST.RPT · paragraph 3100-CALC-ACCOUNT-INTEREST
          </div>
          <h2 className="t-huge" style={{ margin: '10px 0 0' }}>
            {attempt === 1 ? (
              <>
                Record 47 <span className="c-so">diverges</span>
                <br />
                <span className="outline">at line 571</span>
              </>
            ) : (
              <>
                Repaired <span className="c-ph">at 571</span>
                <br />
                <span className="outline">1 record left</span>
              </>
            )}
          </h2>
        </div>
        <div style={{ display: 'grid', gap: 10, justifyItems: 'end' }}>
          <div style={{ display: 'flex', border: '1px solid var(--edge-2)' }}>
            {([1, 2] as const).map((a) => (
              <button
                key={a}
                onClick={() => setAttempt(a)}
                className="t-mono"
                style={{
                  padding: '12px 18px',
                  fontSize: 12,
                  letterSpacing: '0.14em',
                  background: attempt === a ? (a === 1 ? 'var(--sodium)' : 'var(--phosphor)') : 'transparent',
                  color: attempt === a ? 'var(--void)' : 'var(--ash)',
                  minHeight: 44,
                }}
              >
                ATTEMPT {a} · {a === 1 ? 'HALF_EVEN' : 'HALF_UP'}
              </button>
            ))}
          </div>
          <button className="t-tag" onClick={() => setFlat((f) => !f)} style={{ minHeight: 30 }}>
            {flat ? '◇ Tilt slabs' : '▭ Flatten slabs'}
          </button>
        </div>
      </div>

      <div ref={stage} className={`slab-stage ${flat ? 'flat' : ''}`} style={{ marginTop: 18 }}>
        <svg className="threads">
          <defs>
            <filter id="glow" x="-20%" y="-20%" width="140%" height="140%">
              <feGaussianBlur stdDeviation="3" result="b" />
              <feMerge>
                <feMergeNode in="b" />
                <feMergeNode in="SourceGraphic" />
              </feMerge>
            </filter>
          </defs>
          {paths.map((p) => {
            const color = p.status === 'mismatch' ? '#ff8a2a' : p.status === 'repaired' ? '#8cffa8' : '#8cffa8';
            const active = hover == null || hover === p.cobol;
            const big = p.status !== 'match';
            return (
              <g key={`${p.cobol}-${p.java}`} style={{ opacity: active ? 1 : 0.12, transition: 'opacity .3s' }}>
                <path d={p.d} fill="none" stroke={color} strokeOpacity={big ? 0.35 : 0.18} strokeWidth={big ? 6 : 3} />
                <path
                  d={p.d}
                  fill="none"
                  stroke={color}
                  strokeWidth={big ? 1.8 : 1}
                  strokeDasharray={p.status === 'mismatch' ? '3 5' : '60 400'}
                  filter="url(#glow)"
                  style={{ animation: `${p.status === 'mismatch' ? 'fray' : 'pulse'} ${p.status === 'mismatch' ? 0.6 : 2.6}s linear infinite` }}
                />
              </g>
            );
          })}
        </svg>
        <style>{`@keyframes pulse{from{stroke-dashoffset:460}to{stroke-dashoffset:0}}@keyframes fray{from{stroke-dashoffset:0}to{stroke-dashoffset:16}}`}</style>

        <Slab
          side="left"
          file="INTCALC.cbl"
          sub="legacy · pinned · unmodified"
          lines={COBOL_ACCRUAL}
          refs={cobolRefs}
          kw={COBOL_KW}
          kwCls="kw"
          hotLine={hover}
          misLine={mismatch?.cobol ?? (selNow.legacy_source.line === 571 && attempt === 1 ? 571 : undefined)}
          onHover={setHover}
        />
        <Slab
          side="right"
          file="IntcalcTranslation.java"
          sub={`com.codevouch.gen.intcalc · attempt ${attempt}`}
          lines={java}
          refs={javaRefs}
          kw={JAVA_KW}
          kwCls="kj"
          hotLine={linkedJava ?? null}
          misLine={mismatch?.java}
          onHover={(n) => setHover(n == null ? null : threads.find((t) => t.java === n)?.cobol ?? null)}
        />
      </div>

      {/* ── Parity board (C3) + why panel ───────────────── */}
      <div style={{ display: 'grid', gridTemplateColumns: 'minmax(0,1.6fr) minmax(280px,1fr)', gap: 24, marginTop: 10 }} className="ev-split">
        <div>
          <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: 10 }}>
            <span className="t-tag">Parity board · record-level diff</span>
            <span className="t-tag">
              verdict{' '}
              <b className={diffs.some((d) => d.now === 'mismatch') ? 'c-so' : 'c-ph'}>
                {diffs.some((d) => d.now === 'mismatch') ? 'mismatch' : 'match'}
              </b>
            </span>
          </div>
          <div className="flap-board">
            <div className="flap-row t-tag" style={{ background: 'transparent', border: 0, paddingBlock: 0 }}>
              <span>Rec</span>
              <span className="hide-sm">Field</span>
              <span>Legacy COBOL</span>
              <span>Java candidate</span>
              <span className="hide-sm">Kind</span>
            </div>
            {diffs.map((d) => (
              <button
                key={d.record}
                className={`flap-row ${sel.record === d.record ? 'sel' : ''}`}
                onClick={() => setSel(d)}
                onMouseEnter={() => d.legacy_source.line === 571 && setHover(571)}
                onMouseLeave={() => setHover(null)}
                style={{ textAlign: 'left', borderColor: d.now === 'match' ? 'rgba(140,255,168,.35)' : undefined }}
              >
                <span className="t-big" style={{ fontSize: 30 }}>
                  {d.record}
                </span>
                <span className="hide-sm t-mono" style={{ fontSize: 11 }}>
                  {d.field}
                  <br />
                  <span className="c-ash">{d.pic}</span>
                </span>
                <span className="c-ph">
                  <SplitFlap key={`l${attempt}${d.record}`} value={d.legacy} />
                </span>
                <span className="c-co">
                  <SplitFlap key={`c${attempt}${d.record}`} value={d.candidate} compare={d.legacy} />
                </span>
                <span className="hide-sm">
                  <span className={`flag ${d.now === 'match' ? 'io' : ''}`} style={d.now === 'match' ? { color: 'var(--phosphor)', borderColor: 'var(--phosphor)' } : undefined}>
                    {d.now === 'match' ? 'match' : d.kind}
                  </span>
                  <div className="lineref" style={{ marginTop: 6, display: 'inline-block' }}>
                    :{d.legacy_source.line}
                  </div>
                </span>
              </button>
            ))}
          </div>
        </div>

        <AnimatePresence mode="wait">
          <motion.aside
            key={`${selNow.record}-${attempt}`}
            className="panel corners"
            style={{ padding: 22 }}
            initial={{ opacity: 0, rotateY: 30, x: 30 }}
            animate={{ opacity: 1, rotateY: 0, x: 0 }}
            exit={{ opacity: 0, rotateY: -20 }}
            transition={{ duration: 0.5 }}
          >
            <div className="t-tag">Why record {selNow.record} {selNow.now === 'match' ? 'now matches' : 'diverges'}</div>
            {selNow.kind === 'rounding' ? (
              <>
                <div className="t-mono" style={{ fontSize: 13, marginTop: 14 }}>
                  unrounded (from runtime trace)
                </div>
                <div className="t-big" style={{ fontSize: 44 }}>
                  {UNROUNDED[selNow.record]}
                </div>
                <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 12, marginTop: 14 }}>
                  <div>
                    <div className="t-tag c-ph">COBOL ROUNDED</div>
                    <div className="t-mono" style={{ fontSize: 13 }}>half away from zero</div>
                    <div className="t-big c-ph" style={{ fontSize: 34 }}>{selNow.legacy}</div>
                  </div>
                  <div>
                    <div className="t-tag c-co">Java {attempt === 1 ? 'HALF_EVEN' : 'HALF_UP'}</div>
                    <div className="t-mono" style={{ fontSize: 13 }}>{attempt === 1 ? 'half to even' : 'half away from zero'}</div>
                    <div className={`t-big ${selNow.now === 'match' ? 'c-ph' : 'c-so'}`} style={{ fontSize: 34 }}>
                      {selNow.candidate}
                    </div>
                  </div>
                </div>
                <p className="t-note" style={{ fontSize: 17, marginBottom: 0 }}>
                  {attempt === 1
                    ? 'Attempt 1 trusted the comment at lines 355–357. The code says otherwise, and Stage 2 had already locked that in.'
                    : 'Repair attempt 2 switched to HALF_UP. Repair set 64/64; no regression, so no revert.'}
                </p>
              </>
            ) : (
              <>
                <div className="t-big" style={{ fontSize: 40, marginTop: 14 }}>
                  {UNROUNDED[selNow.record]}
                </div>
                <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 12, marginTop: 14 }}>
                  <div>
                    <div className="t-tag c-ph">COBOL days</div>
                    <div className="t-big c-ph" style={{ fontSize: 44 }}>{selNow.legacy}</div>
                  </div>
                  <div>
                    <div className="t-tag c-co">Java days</div>
                    <div className="t-big c-so" style={{ fontSize: 44 }}>{selNow.candidate}</div>
                  </div>
                </div>
                <p className="t-note" style={{ fontSize: 17 }}>
                  Held-out only. The repair loop never sees held-out cases, so this one goes to the reviewer as is, traced to
                  INTCALC.cbl:545.
                </p>
              </>
            )}
            <button className="btn" style={{ marginTop: 10, width: '100%', justifyContent: 'space-between' }} onClick={onNext}>
              Send to review <span>→</span>
            </button>
          </motion.aside>
        </AnimatePresence>
      </div>
      <style>{`@media(max-width:1000px){.ev-split{grid-template-columns:minmax(0,1fr)!important}}`}</style>
    </div>
  );
}

function Slab({
  side,
  file,
  sub,
  lines,
  refs,
  kw,
  kwCls,
  hotLine,
  misLine,
  onHover,
}: {
  side: 'left' | 'right';
  file: string;
  sub: string;
  lines: CodeLine[];
  refs: React.MutableRefObject<Record<number, HTMLDivElement | null>>;
  kw: RegExp;
  kwCls: string;
  hotLine: number | null;
  misLine?: number;
  onHover: (n: number | null) => void;
}) {
  return (
    <motion.div
      style={{ transformStyle: 'preserve-3d' }}
      initial={{ opacity: 0, y: 60 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 1, delay: side === 'left' ? 0.1 : 0.25 }}
    >
    <div className={`slab ${side}`}>
      <div className="slab-head">
        <div>
          <div className="t-mono" style={{ fontSize: 13, fontWeight: 600, color: side === 'left' ? 'var(--phosphor)' : 'var(--cobalt)' }}>
            {file}
          </div>
          <div className="t-tag" style={{ fontSize: 9.5 }}>
            {sub}
          </div>
        </div>
        <span className="t-tag">{side === 'left' ? 'Legacy' : 'Candidate'}</span>
      </div>
      <div className="code">
        {lines.map((l) => (
          <div
            key={l.n}
            ref={(el) => {
              refs.current[l.n] = el;
            }}
            data-hot
            className={`ln k-${l.kind} ${hotLine === l.n ? 'hot' : ''} ${misLine === l.n ? 'mis' : ''}`}
            onMouseEnter={() => onHover(l.n)}
            onMouseLeave={() => onHover(null)}
          >
            <span className="no">{l.n}</span>
            <span className="tx">{l.kind === 'comment' ? l.text : <Fragment>{hl(l.text, kw, kwCls)}</Fragment>}</span>
          </div>
        ))}
      </div>
    </div>
    </motion.div>
  );
}
