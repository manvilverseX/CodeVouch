'use client';

import { AnimatePresence, motion } from 'framer-motion';
import { Fragment, useCallback, useEffect, useLayoutEffect, useMemo, useRef, useState } from 'react';
import { EmptyCase } from '../bits';
import CodeEditor from '../CodeEditor';
import { SplitFlap } from '../fx';
import { BUNDLED_COBOL_SAMPLES, resolveBundledSource } from '@/data/cobol-samples';
import type { CaseController } from '@/hooks/useCase';
import { parityScore, shortCase, type CaseDiff, type SourceTarget } from '@/lib/case-data';
import { linkLines, toLines, type CodeLine } from '@/lib/line-links';

const COBOL_KW = /\b(MOVE|COMPUTE|ROUNDED|IF|ELSE|END-IF|ADD|TO|AND|OR|NOT|ZEROS|SPACES|PERFORM|VARYING|UNTIL|EVALUATE|END-EVALUATE|WHEN|OTHER|DISPLAY|STRING|END-STRING|DELIMITED|INTO|EXIT|DIVIDE|GIVING|REMAINDER)\b/g;
const JAVA_KW = /\b(BigDecimal|RoundingMode|HALF_EVEN|HALF_UP|String|if|else|int|long|boolean|return|new|private|public|static|final|void|for|while|switch|case|break)\b/g;

const COBOL_WINDOW = 18;
const JAVA_WINDOW = 26;
const FLAPS = 8;
const BOARD_PREVIEW = 5;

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

/** Long values do not fit on flaps, so show the stretch around the first difference. */
function flapPair(legacy: string, candidate: string) {
  const size = Math.max(legacy.length, candidate.length);
  if (size <= FLAPS) return { legacy, candidate, note: null };
  const a = legacy.padEnd(size);
  const b = candidate.padEnd(size);
  let first = 0;
  while (first < size && a[first] === b[first]) first += 1;
  const from = Math.max(0, Math.min(first - 2, size - FLAPS));
  return {
    legacy: a.slice(from, from + FLAPS),
    candidate: b.slice(from, from + FLAPS),
    note: `characters ${from + 1}–${from + FLAPS}`,
  };
}

const diffTarget = (d: CaseDiff): SourceTarget | null =>
  d.legacy_source
    ? { file: d.legacy_source.file, start: d.legacy_source.line, end: d.legacy_source.line, label: d.caseId, tone: 'error' }
    : null;

type Path = { d: string; mis: boolean; cobol: number; java: number };

export default function Trace({
  c,
  target,
  setTarget,
  onNext,
}: {
  c: CaseController;
  target: SourceTarget | null;
  setTarget: (t: SourceTarget) => void;
  onNext: () => void;
}) {
  const { facts, rules, changes, module } = c;
  const [mode, setMode] = useState<'threads' | 'source'>('threads');
  const [flat, setFlat] = useState(false);
  const [hover, setHover] = useState<number | null>(null);
  const [selKey, setSelKey] = useState<string | null>(null);
  const [allCases, setAllCases] = useState(false);

  const [javaFocus, setJavaFocus] = useState<{ start: number; end: number; label: string } | null>(null);
  const diffs = facts.diffs;

  // Keep javaFocus synced whenever target changes from another screen or dropdown, clearing stale ranges.
  useEffect(() => {
    if (!target) {
      setJavaFocus(null);
      return;
    }
    const matchingUnit = changes.find(
      (u) =>
        u.mapping_basis === 'translator_named_paragraph' &&
        (u.legacy_lines ?? []).some((l) => l.file === target.file && l.start <= target.end && target.start <= l.end),
    );
    if (matchingUnit?.java_lines) {
      setJavaFocus({
        start: matchingUnit.java_lines.start,
        end: matchingUnit.java_lines.end,
        label: matchingUnit.title || matchingUnit.change_id,
      });
    } else {
      setJavaFocus(null);
    }
  }, [target, changes]);
  const firstRule = rules[0]?.lines[0];
  const focus: SourceTarget | null =
    target ??
    diffs.map(diffTarget).find((t) => t !== null) ??
    (firstRule ? { file: firstRule.file, start: firstRule.start, end: firstRule.end, label: rules[0].rule_id, tone: 'info' } : null);

  const change = changes.find((x) => x.java_code.trim()) ?? null;
  const wholeJava = c.run?.java_code || changes.map((x) => x.java_code).join('');
  const javaFile = change ? `${change.java_class || change.change_id}.java` : '';

  const cobolFile = focus ? resolveBundledSource(focus.file) : null;
  const { cobol, java, links } = useMemo(() => {
    if (!cobolFile || !focus) return { cobol: [], java: [], links: [] };
    const all = toLines(cobolFile.source, 'cobol');
    const span = focus.end - focus.start + 1;
    const lead = Math.max(2, Math.floor((COBOL_WINDOW - Math.min(span, COBOL_WINDOW)) / 2));
    const from = Math.max(0, Math.min(focus.start - 1 - lead, all.length - COBOL_WINDOW));
    const cobolLines = all.slice(from, Math.max(from + COBOL_WINDOW, Math.min(focus.end + 2, from + 40)));
    const javaLines = wholeJava ? toLines(wholeJava, 'java') : [];
    const { javaStart: heuristicStart, links: found } = linkLines(cobolLines, javaLines, JAVA_WINDOW);
    const javaStart = javaFocus
      ? Math.max(0, Math.min(javaFocus.start - 3, Math.max(0, javaLines.length - JAVA_WINDOW)))
      : heuristicStart;
    return { cobol: cobolLines, java: javaLines.slice(javaStart, javaStart + JAVA_WINDOW), links: found };
  }, [cobolFile?.source, focus?.start, focus?.end, wholeJava, javaFocus]); // eslint-disable-line react-hooks/exhaustive-deps

  const inFocus = useCallback((n: number) => Boolean(focus && n >= focus.start && n <= focus.end), [focus]);

  // ── threads ────────────────────────────────────
  const stage = useRef<HTMLDivElement>(null);
  const cobolRefs = useRef<Record<number, HTMLDivElement | null>>({});
  const javaRefs = useRef<Record<number, HTMLDivElement | null>>({});
  const [paths, setPaths] = useState<Path[]>([]);

  const measure = useCallback(() => {
    const root = stage.current?.getBoundingClientRect();
    if (!root) return;
    const out: Path[] = [];
    for (const l of links) {
      const a = cobolRefs.current[l.cobol]?.getBoundingClientRect();
      const b = javaRefs.current[l.java]?.getBoundingClientRect();
      if (!a || !b || a.right > b.left) continue; // stacked on narrow screens
      const x1 = a.right - root.left;
      const y1 = a.top + a.height / 2 - root.top;
      const x2 = b.left - root.left;
      const y2 = b.top + b.height / 2 - root.top;
      const mx = (x1 + x2) / 2;
      out.push({
        d: `M${x1},${y1} C${mx},${y1} ${mx},${y2} ${x2},${y2}`,
        mis: focus?.tone === 'error' && inFocus(l.cobol),
        cobol: l.cobol,
        java: l.java,
      });
    }
    setPaths(out);
  }, [links, focus?.tone, inFocus]);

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
  }, [measure, flat, mode]);

  useEffect(() => {
    const ro = new ResizeObserver(() => measure());
    if (stage.current) ro.observe(stage.current);
    window.addEventListener('scroll', measure, { passive: true });
    return () => {
      ro.disconnect();
      window.removeEventListener('scroll', measure);
    };
  }, [measure, mode]);

  // ── parity board ───────────────────────────────
  const rows = useMemo(
    () => [
      ...diffs.map((d, i) => ({ key: `d${i}`, caseId: d.caseId, channel: d.channel, diff: d as CaseDiff | null, verdict: 'mismatch' })),
      ...facts.parity
        .filter((p) => (p.diffs?.length ?? 0) === 0)
        .map((p, i) => ({ key: `p${i}`, caseId: p.case_id, channel: p.channel, diff: null as CaseDiff | null, verdict: p.verdict as string })),
    ],
    [diffs, facts.parity],
  );
  const sel = rows.find((r) => r.key === selKey) ?? rows[0] ?? null;
  const score = parityScore(facts.parity);

  if (!c.run) {
    return (
      <div className="view">
        <Header module={module} runId={null} title={<>Nothing <span className="outline">to trace yet</span></>} mode="source" setMode={null} />
        <EmptyCase title={`No ${module} run open`}>Open or start a run to see its Java beside the COBOL. The source itself is below.</EmptyCase>
        <SourceExplorer c={c} target={target} />
      </div>
    );
  }

  const title =
    focus?.tone === 'error' ? (
      <>
        {shortCase(focus.label)} <span className="c-so">diverges</span>
        <br />
        <span className="outline">at line {focus.start}</span>
      </>
    ) : diffs.length === 0 && score.total > 0 && score.ok === score.total && !target ? (
      <>
        {score.ok}/{score.total} <span className="c-ph">match</span>
        <br />
        <span className="outline">across compared inputs</span>
      </>
    ) : (
      <>
        {focus ? focus.label.replace(`R-${module}-`, 'Rule ') : 'Source'}
        <br />
        <span className="outline">{focus ? (focus.start === focus.end ? `at line ${focus.start}` : `lines ${focus.start}–${focus.end}`) : 'trace'}</span>
      </>
    );

  return (
    <div className="view">
      <Header module={module} runId={c.run.run_id} title={title} file={focus?.file} mode={mode} setMode={setMode}>
        <select
          className="field"
          aria-label="Jump to a difference or rule"
          value=""
          onChange={(e) => {
            const [kind, i] = e.target.value.split(':');
            if (kind === 'd') {
              const d = diffs[Number(i)];
              const t = diffTarget(d);
              if (t) setTarget(t);
              if (d?.candidate_lines) {
                setJavaFocus({ start: d.candidate_lines.start, end: d.candidate_lines.end, label: d.candidate_change_id ?? d.caseId });
              } else {
                setJavaFocus(null);
              }
            } else if (kind === 'u') {
              const u = changes[Number(i)];
              const l = u?.legacy_lines?.[0];
              if (l) setTarget({ file: l.file, start: l.start, end: l.end, label: u.title || u.change_id, tone: 'info' });
              if (u?.java_lines) setJavaFocus({ start: u.java_lines.start, end: u.java_lines.end, label: u.title || u.change_id });
              else setJavaFocus(null);
            } else {
              const r = rules[Number(i)];
              const l = r?.lines[0];
              if (l) setTarget({ file: l.file, start: l.start, end: l.end, label: r.rule_id, tone: 'info' });
              setJavaFocus(null);
            }
          }}
          style={{ maxWidth: 300 }}
        >
          <option value="" disabled>
            Jump to a difference, unit, or rule
          </option>
          {changes.map((u, i) => (
            <option key={u.change_id} value={`u:${i}`}>
              Unit: {u.title || u.change_id} ({u.mapping_basis === 'translator_named_paragraph' ? 'checked link' : 'unmapped'})
            </option>
          ))}
          {diffs.map((d, i) =>
            d.legacy_source ? (
              <option key={`d${i}`} value={`d:${i}`}>
                {d.caseId} differs · :{d.legacy_source.line}
              </option>
            ) : null,
          )}
          {rules.map((r, i) =>
            r.lines[0] ? (
              <option key={r.rule_id} value={`r:${i}`}>
                {r.rule_id} · {r.lines[0].file}:{r.lines[0].start}
              </option>
            ) : null,
          )}
        </select>
        {mode === 'threads' && (
          <button className="t-tag" onClick={() => setFlat((f) => !f)} style={{ minHeight: 30 }}>
            {flat ? '◇ Tilt slabs' : '▭ Flatten slabs'}
          </button>
        )}
      </Header>

      {mode === 'source' ? (
        <SourceExplorer c={c} target={focus} />
      ) : !cobolFile ? (
        <EmptyCase title="No source line to show">
          {focus ? `${focus.file} is not one of the bundled COBOL files.` : 'This run returned no rules and no differences.'}
        </EmptyCase>
      ) : (
        <>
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
                const color = p.mis ? '#ff8a2a' : '#8cffa8';
                const active = hover == null || hover === p.cobol;
                const big = inFocus(p.cobol);
                return (
                  <g key={`${p.cobol}-${p.java}`} style={{ opacity: active ? 1 : 0.12, transition: 'opacity .3s' }}>
                    <path d={p.d} fill="none" stroke={color} strokeOpacity={big ? 0.35 : 0.18} strokeWidth={big ? 6 : 3} />
                    <path
                      d={p.d}
                      fill="none"
                      stroke={color}
                      strokeWidth={big ? 1.8 : 1}
                      strokeDasharray={p.mis ? '3 5' : '60 400'}
                      filter="url(#glow)"
                      style={{ animation: `${p.mis ? 'fray' : 'pulse'} ${p.mis ? 0.6 : 2.6}s linear infinite` }}
                    />
                  </g>
                );
              })}
            </svg>
            <style>{`@keyframes pulse{from{stroke-dashoffset:460}to{stroke-dashoffset:0}}@keyframes fray{from{stroke-dashoffset:0}to{stroke-dashoffset:16}}`}</style>

            <Slab
              side="left"
              file={cobolFile.filename}
              sub="legacy · pinned · unmodified"
              lines={cobol}
              refs={cobolRefs}
              kw={COBOL_KW}
              kwCls="kw"
              hotLine={hover}
              mark={(n) => (inFocus(n) ? (focus?.tone === 'error' ? 'mis' : 'foc') : '')}
              onHover={setHover}
            />
            {change ? (
              <Slab
                side="right"
                file={javaFile}
                sub={`${change.java_package || 'generated'} · ${change.state}`}
                lines={java}
                refs={javaRefs}
                kw={JAVA_KW}
                kwCls="kj"
                hotLine={hover == null ? null : links.find((l) => l.cobol === hover)?.java ?? null}
                mark={(n) => {
                  if (javaFocus && n >= javaFocus.start && n <= javaFocus.end) return focus?.tone === 'error' ? 'mis' : 'foc';
                  const l = links.find((x) => x.java === n);
                  return l && inFocus(l.cobol) ? (focus?.tone === 'error' ? 'mis' : 'foc') : '';
                }}
                onHover={(n) => setHover(n == null ? null : links.find((l) => l.java === n)?.cobol ?? null)}
              />
            ) : (
              <div className="slab right" style={{ display: 'grid', placeItems: 'center', padding: 40 }}>
                <p className="t-note">This run returned no Java.</p>
              </div>
            )}
          </div>
          <p className="c-ash" style={{ fontSize: 13, margin: '0 0 28px' }}>
            {javaFocus
              ? `Checked unit link (${javaFocus.label}, Java lines ${javaFocus.start}–${javaFocus.end}): translator-named paragraph checked against COBOL source.`
              : links.length > 0
                ? 'Name-matching reading aid: threads join lines that use similar names or text (not a checked translator link).'
                : 'No thread is drawn: these COBOL lines share no names or text with the Java.'}
          </p>
        </>
      )}

      {/* ── Parity board (C3) + why panel ───────────────── */}
      <div style={{ display: 'grid', gridTemplateColumns: 'minmax(0,1.6fr) minmax(280px,1fr)', gap: 24, marginTop: 10 }} className="ev-split">
        <div>
          <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: 10 }}>
            <span className="t-tag">Parity board · record-level diff</span>
            <span className="t-tag">
              verdict{' '}
              <b className={score.total > 0 && score.ok === score.total ? 'c-ph' : 'c-so'}>
                {score.total === 0 ? 'not compared' : score.ok === score.total ? 'match' : diffs.length ? 'mismatch' : 'check results'}
              </b>
            </span>
          </div>
          {rows.length === 0 ? (
            <EmptyCase title="No parity records">This run returned no comparison results.</EmptyCase>
          ) : (
            <div className="flap-board">
              <div className="flap-row t-tag" style={{ background: 'transparent', border: 0, paddingBlock: 0 }}>
                <span>Case</span>
                <span className="hide-sm">Field</span>
                <span>Legacy COBOL</span>
                <span>Java candidate</span>
                <span className="hide-sm">Kind</span>
              </div>
              {(allCases ? rows : rows.slice(0, BOARD_PREVIEW)).map((r) => {
                const d = r.diff;
                const pair = d ? flapPair(d.legacy, d.candidate) : null;
                const matched = r.verdict === 'match';
                return (
                  <button
                    key={r.key}
                    className={`flap-row ${sel?.key === r.key ? 'sel' : ''}`}
                    onClick={() => {
                      setSelKey(r.key);
                      const t = d && diffTarget(d);
                      if (t) setTarget(t);
                      if (d?.candidate_lines) {
                        setJavaFocus({
                          start: d.candidate_lines.start,
                          end: d.candidate_lines.end,
                          label: d.candidate_change_id ?? d.caseId,
                        });
                      } else {
                        setJavaFocus(null);
                      }
                    }}
                    onMouseEnter={() => d?.legacy_source && cobol.some((l) => l.n === d.legacy_source!.line) && setHover(d.legacy_source.line)}
                    onMouseLeave={() => setHover(null)}
                    style={{ textAlign: 'left', borderColor: matched ? 'rgba(140,255,168,.35)' : undefined }}
                  >
                    <span className="t-big" style={{ fontSize: r.caseId.split('-').length > 2 ? 19 : 30 }}>
                      {shortCase(r.caseId)}
                    </span>
                    <span className="hide-sm t-mono" style={{ fontSize: 11 }}>
                      {d ? d.field : 'all fields'}
                      <br />
                      <span className="c-ash">{d ? d.pic : r.channel}</span>
                    </span>
                    <span className="c-ph">
                      <SplitFlap value={pair ? pair.legacy : 'COBOL'} />
                    </span>
                    <span className="c-co">
                      <SplitFlap value={pair ? pair.candidate : r.verdict.slice(0, FLAPS).toUpperCase()} compare={pair?.legacy} />
                    </span>
                    <span className="hide-sm">
                      <span
                        className="flag"
                        style={matched ? { color: 'var(--phosphor)', borderColor: 'var(--phosphor)' } : undefined}
                      >
                        {d ? d.kind : r.verdict.replace('_', ' ')}
                      </span>
                      {d?.legacy_source && (
                        <div className="lineref" style={{ marginTop: 6, display: 'inline-block' }}>
                          :{d.legacy_source.line}
                        </div>
                      )}
                    </span>
                  </button>
                );
              })}
              {rows.length > BOARD_PREVIEW && (
                <button className="t-tag" style={{ minHeight: 44, textAlign: 'left' }} onClick={() => setAllCases((a) => !a)}>
                  {allCases ? '− Show fewer' : `+ ${rows.length - BOARD_PREVIEW} more cases`}
                </button>
              )}
            </div>
          )}
        </div>

        <AnimatePresence mode="wait">
          <motion.aside
            key={sel?.key ?? 'none'}
            className="panel corners"
            style={{ padding: 22, alignSelf: 'start' }}
            initial={{ opacity: 0, rotateY: 30, x: 30 }}
            animate={{ opacity: 1, rotateY: 0, x: 0 }}
            exit={{ opacity: 0, rotateY: -20 }}
            transition={{ duration: 0.5 }}
          >
            {sel?.diff ? (
              <>
                <div className="t-tag">
                  Why {sel.caseId} diverges · record {sel.diff.record}
                </div>
                <div className="t-big" style={{ fontSize: 40, marginTop: 14 }}>
                  {sel.diff.kind === 'other' ? 'Different text' : sel.diff.kind}
                </div>
                <div style={{ display: 'grid', gap: 14, marginTop: 14 }}>
                  <div>
                    <div className="t-tag c-ph">COBOL wrote</div>
                    <div className="t-mono c-ph" style={{ fontSize: 13, whiteSpace: 'pre-wrap', overflowWrap: 'anywhere' }}>{sel.diff.legacy || '(nothing)'}</div>
                  </div>
                  <div>
                    <div className="t-tag c-co">Java wrote</div>
                    <div className="t-mono c-so" style={{ fontSize: 13, whiteSpace: 'pre-wrap', overflowWrap: 'anywhere' }}>{sel.diff.candidate || '(nothing)'}</div>
                  </div>
                </div>
                <p className="t-note" style={{ fontSize: 17 }}>
                  {flapPair(sel.diff.legacy, sel.diff.candidate).note
                    ? `The board shows ${flapPair(sel.diff.legacy, sel.diff.candidate).note}, where they first differ. `
                    : ''}
                  {facts.heldoutCaseIds.includes(sel.caseId)
                    ? 'Held-out only: the repair loop never sees this input, so it goes to the reviewer as is.'
                    : facts.repairCaseIds.includes(sel.caseId)
                      ? 'This input was in the repair set and still differs after repair, so it goes to the reviewer as is.'
                      : 'It goes to the reviewer as is.'}
                </p>
              </>
            ) : sel ? (
              <>
                <div className="t-tag">Case {sel.caseId}</div>
                <div className={`t-big ${sel.verdict === 'match' ? 'c-ph' : 'c-so'}`} style={{ fontSize: 40, marginTop: 14 }}>
                  {sel.verdict === 'match' ? 'No difference' : sel.verdict.replace('_', ' ')}
                </div>
                <p className="t-note" style={{ fontSize: 17 }}>
                  {sel.verdict === 'match'
                    ? `COBOL and Java gave the same ${sel.channel} output for this input. The backend returns values only for fields that differ.`
                    : sel.verdict === 'skipped'
                      ? 'This input was not compared with COBOL.'
                      : 'Check the recorded verdict. No field-level comparison is available for this result.'}
                </p>
              </>
            ) : (
              <div className="t-tag">No case selected</div>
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

function Header({
  module,
  runId,
  title,
  file,
  mode,
  setMode,
  children,
}: {
  module: string;
  runId: string | null;
  title: React.ReactNode;
  file?: string;
  mode: 'threads' | 'source';
  setMode: ((m: 'threads' | 'source') => void) | null;
  children?: React.ReactNode;
}) {
  return (
    <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'end', gap: 24, flexWrap: 'wrap', marginBottom: setMode ? 0 : 24 }}>
      <div>
        <div className="t-tag">
          Case {module}
          {runId ? `-${runId.slice(0, 8)}` : ''}
          {file ? ` · ${file}` : ''} · COBOL against Java
        </div>
        <h2 className="t-huge" style={{ margin: '10px 0 0' }}>
          {title}
        </h2>
      </div>
      {setMode && (
        <div style={{ display: 'grid', gap: 10, justifyItems: 'end' }}>
          <div className="segments">
            <button aria-pressed={mode === 'threads'} onClick={() => setMode('threads')}>
              Threads
            </button>
            <button aria-pressed={mode === 'source'} onClick={() => setMode('source')}>
              Full source
            </button>
          </div>
          {children}
        </div>
      )}
    </div>
  );
}

/** Whole files in Monaco: the program, its copybooks, and the generated Java. */
function SourceExplorer({ c, target }: { c: CaseController; target: SourceTarget | null }) {
  const sample = BUNDLED_COBOL_SAMPLES[c.module];
  const firstChange = c.changes.find((x) => x.java_code.trim()) ?? null;
  const wholeJava = c.run?.java_code || c.changes.map((x) => x.java_code).join('');
  const javaFiles =
    wholeJava.trim() && firstChange
      ? [{ name: `${firstChange.java_class || firstChange.change_id}.java`, code: wholeJava }]
      : [];
  const targetFile = target ? (javaFiles.find((j) => j.name === target.file)?.name ?? resolveBundledSource(target.file)?.filename) : undefined;
  const [file, setFile] = useState(targetFile ?? sample.filename);
  useEffect(() => setFile(targetFile ?? sample.filename), [targetFile, sample.filename, target]);

  const java = javaFiles.find((j) => j.name === file);
  const cobol = java ? null : resolveBundledSource(file);
  const highlight = useMemo(
    () => (target && targetFile === file ? { start: target.start, end: target.end, tone: target.tone } : null),
    [target, targetFile, file],
  );

  return (
    <div className="panel corners" style={{ marginTop: 24, marginBottom: 28 }}>
      <div className="slab-head" style={{ flexWrap: 'wrap', gap: 10 }}>
        <div className="segments" style={{ flexWrap: 'wrap' }}>
          {[sample.filename, ...sample.copybooks, ...javaFiles.map((j) => j.name)].map((name) => (
            <button key={name} aria-pressed={name === file} onClick={() => setFile(name)} style={{ textTransform: 'none', letterSpacing: 0 }}>
              {name}
            </button>
          ))}
        </div>
        <span className="t-tag">
          {java ? 'Generated Java' : cobol?.isCopybook ? 'Copybook' : 'COBOL'} · read only
          {highlight ? ` · :${highlight.start}${highlight.end !== highlight.start ? `–${highlight.end}` : ''} ${target?.label}` : ''}
        </span>
      </div>
      <div style={{ height: 560 }}>
        <CodeEditor value={java?.code ?? cobol?.source ?? ''} language={java ? 'java' : 'plaintext'} readOnly highlight={highlight} />
      </div>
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
  mark,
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
  mark: (n: number) => string;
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
              className={`ln k-${l.kind} ${hotLine === l.n ? 'hot' : ''} ${mark(l.n)}`}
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
