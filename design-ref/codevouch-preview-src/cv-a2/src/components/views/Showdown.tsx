'use client';

import { motion } from 'framer-motion';
import { Count } from '../fx';
import { ARMS } from '@/lib/mock';

export default function Showdown({ onNext }: { onNext: () => void }) {
  return (
    <div className="view">
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'end', gap: 24, flexWrap: 'wrap' }}>
        <div>
          <div className="t-tag">Baseline ladder · INTCALC · N=5 runs per arm · identical inputs</div>
          <h2 className="t-huge" style={{ margin: '10px 0 0' }}>
            Same inputs.
            <br />
            <span className="outline">Three arms.</span>
          </h2>
        </div>
        <div className="pill-mock" style={{ maxWidth: 360, whiteSpace: 'normal', lineHeight: 1.5, letterSpacing: '0.08em' }}>
          ILLUSTRATIVE NUMBERS. No scored runs exist yet; the real page reads eval/RESULTS.md and reports every run, failures
          included.
        </div>
      </div>

      <div className="towers" style={{ marginTop: 40 }}>
        {ARMS.map((a, i) => (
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
              <div className="t-tag">held-out record parity</div>
            </motion.div>
            <motion.div
              className="col"
              initial={{ height: 0 }}
              animate={{ height: `${a.parity * 72}%` }}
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
              <th>Runs (N=5)</th>
              <th>Held-out parity</th>
              <th>Wall time</th>
              <th>Tokens</th>
              <th>List-price equiv.</th>
            </tr>
          </thead>
          <tbody>
            {ARMS.map((a) => (
              <tr key={a.arm}>
                <td className={a.arm === 'B2' ? 'c-ph' : ''} style={{ fontWeight: 600 }}>
                  {a.arm}
                </td>
                <td>
                  <span style={{ display: 'inline-flex', gap: 4, verticalAlign: 'middle' }}>
                    {Array.from({ length: 5 }, (_, i) => (
                      <i
                        key={i}
                        title={i < a.runs.ok ? 'completed' : 'failed'}
                        style={{
                          width: 11,
                          height: 11,
                          display: 'inline-block',
                          background: i < a.runs.ok ? 'var(--bone)' : 'transparent',
                          border: `1px solid ${i < a.runs.ok ? 'var(--bone)' : 'var(--sodium)'}`,
                        }}
                      />
                    ))}
                  </span>{' '}
                  <span className="c-ash">
                    {a.runs.ok} ok · {a.runs.failed} failed
                  </span>
                </td>
                <td>{(a.parity * 100).toFixed(0)}%</td>
                <td>{a.wallMin.toFixed(1)} min</td>
                <td>{a.tokensK}k</td>
                <td>₹{a.costInr.toFixed(2)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="t-note" style={{ maxWidth: 760 }}>
        B2 costs more tokens and more minutes. That trade is shown, not hidden: the question for a reviewer is what one
        diverging rupee costs downstream.
      </p>
      <button className="btn" onClick={onNext}>
        Open the ledger →
      </button>
    </div>
  );
}
