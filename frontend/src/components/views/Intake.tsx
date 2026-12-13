'use client';

import { motion } from 'framer-motion';
import { StatusFlag } from '../bits';
import { RiseLines, Scramble, Tilt } from '../fx';
import {
  FEATURE_STATUS,
  FEATURE_STATUS_LABEL,
  FEATURE_STATUS_MEANING,
  FEATURE_STATUS_ORDER,
  type FeatureId,
} from '@/data/feature-status';
import { BUNDLED_COBOL_SAMPLES, type SampleModuleId } from '@/data/cobol-samples';
import { PROJECT_INFO, WORKFLOW_STAGES } from '@/data/project-info';
import type { CaseController } from '@/hooks/useCase';

const lineCount = (id: SampleModuleId) =>
  BUNDLED_COBOL_SAMPLES[id].source.replace(/\r?\n$/, '').split(/\r?\n/).length;

const MODULES: { id: SampleModuleId; lines: number; kind: string; mines: string[] }[] = [
  { id: 'INTCALC', lines: lineCount('INTCALC'), kind: 'Batch · interest accrual', mines: ['COMP-3', 'Hidden clock', 'Comment ≠ code'] },
  { id: 'VALENGN', lines: lineCount('VALENGN'), kind: 'Callable · validation engine', mines: ['LINKAGE', 'X(80) payload', 'stdout'] },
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

const FEATURE_IDS = Object.keys(FEATURE_STATUS) as FeatureId[];

const FACTS: [string, string][] = [
  ['Challenge', PROJECT_INFO.challenge],
  ['Provider', PROJECT_INFO.challengeProvider],
  ['Category', PROJECT_INFO.category],
  ['Primary user', PROJECT_INFO.primaryUser],
];

export default function Intake({ c, onOpen }: { c: CaseController; onOpen: () => void }) {
  const { module } = c;
  const caseText = c.run
    ? `case ${module}-${c.run.run_id.slice(0, 8)}`
    : c.runsState === 'loading'
      ? 'looking for saved runs'
      : `no saved ${module} run`;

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
            <span className={c.health ? 'c-ph' : 'c-so'}>
              ● {c.health ? 'Evidence chain online' : c.healthChecked ? 'Backend offline' : 'Checking backend'}
            </span>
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
              className="t-note hero-aside"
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
                    aria-pressed={module === m.id}
                    disabled={c.executing}
                    onClick={() => c.selectModule(m.id)}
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
              <Scramble text={caseText} delay={1500} />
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

      {/* ── About ───────────────────────────────── */}
      <section aria-label="About CodeVouch" style={{ padding: '90px 0 70px' }}>
        <div className="t-tag">Team</div>
        <h2 className="t-huge" style={{ margin: '10px 0 0' }}>
          {PROJECT_INFO.team.name}
          <br />
          <span className="outline" style={{ fontSize: '0.55em' }}>
            {PROJECT_INFO.team.members.join(' · ')}
          </span>
        </h2>
        <p className="t-note" style={{ maxWidth: 640 }}>
          {PROJECT_INFO.summary}
        </p>
        <a className="btn" href={PROJECT_INFO.repositoryUrl} target="_blank" rel="noreferrer" style={{ textDecoration: 'none' }}>
          GitHub · {PROJECT_INFO.repositoryLabel} ↗
        </a>

        <div className="two-col" style={{ marginTop: 40 }}>
          <div className="panel corners" style={{ padding: '8px 18px' }}>
            <table className="cmp-table">
              <tbody>
                {FACTS.map(([k, v]) => (
                  <tr key={k}>
                    <td className="c-ash">{k}</td>
                    <td>{v}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <div className="panel" style={{ padding: '8px 24px' }}>
            {WORKFLOW_STAGES.map((s) => (
              <div key={s.step} className="rule-row">
                <span className="id">{s.step}</span>
                <div>
                  <b>{s.title}.</b> <span className="c-ash">{s.description}</span>
                </div>
              </div>
            ))}
          </div>
        </div>

        <details className="panel" style={{ marginTop: 24, padding: '18px 24px' }}>
          <summary className="t-big" style={{ fontSize: 30 }}>
            What is finished, and what is not
          </summary>
          {FEATURE_STATUS_ORDER.map((status) => (
            <div key={status} style={{ marginTop: 24 }}>
              <div className="t-tag">
                {FEATURE_STATUS_LABEL[status]} · {FEATURE_STATUS_MEANING[status]}
              </div>
              {FEATURE_IDS.filter((id) => FEATURE_STATUS[id].status === status).map((id) => (
                <div key={id} className="rule-row" style={{ gridTemplateColumns: '180px minmax(0, 1fr)' }}>
                  <span>
                    <StatusFlag feature={id} />
                  </span>
                  <div>
                    <b>{FEATURE_STATUS[id].name}.</b> <span className="c-ash">{FEATURE_STATUS[id].note}</span>
                  </div>
                </div>
              ))}
            </div>
          ))}
        </details>
      </section>
    </div>
  );
}
