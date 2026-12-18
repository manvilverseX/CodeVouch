'use client';

import { motion } from 'framer-motion';
import { useState } from 'react';
import { Scramble } from '../fx';
import type { LedgerEvent } from '@/lib/types';

export default function Ledger({ events }: { events: LedgerEvent[] }) {
  const [verified, setVerified] = useState(-1);
  const [tamper, setTamper] = useState(false);
  const [running, setRunning] = useState(false);

  const verify = () => {
    setRunning(true);
    setVerified(-1);
    events.forEach((_, i) => {
      setTimeout(() => {
        setVerified(i);
        if (i === events.length - 1) setRunning(false);
      }, 260 * (i + 1));
    });
  };

  const brokenAt = tamper ? 4 : -1;

  return (
    <div className="view">
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'end', gap: 24, flexWrap: 'wrap', marginBottom: 26 }}>
        <div>
          <div className="t-tag">Audit ledger · hash = sha256(prev_hash + canonical_json(event))</div>
          <h2 className="t-huge" style={{ margin: '10px 0 0' }}>
            Nothing
            <br />
            <span className="outline">off the record</span>
          </h2>
        </div>
        <div style={{ display: 'flex', gap: 12, flexWrap: 'wrap' }}>
          <button
            className="btn ghost"
            onClick={() => {
              setTamper((t) => !t);
              setVerified(-1);
            }}
            style={tamper ? { borderColor: 'var(--signal)', color: 'var(--signal)' } : undefined}
          >
            {tamper ? '✕ Undo tamper' : 'Simulate tamper'}
          </button>
          <button className="btn solid" onClick={verify} disabled={running}>
            {running ? 'Walking chain…' : 'Verify chain'}
          </button>
        </div>
      </div>

      <div className="ledger">
        {events.map((e, i) => {
          const checked = i <= verified;
          const bad = checked && brokenAt >= 0 && i >= brokenAt;
          return (
            <motion.div
              key={e.seq}
              className={`block ${checked && !bad ? 'ok' : ''} ${bad ? 'tampered' : ''}`}
              initial={{ opacity: 0, x: -40, rotateX: -60 }}
              animate={{ opacity: 1, x: 0, rotateX: 0 }}
              transition={{ delay: i * 0.06, duration: 0.6 }}
            >
              <span className="seq">{String(e.seq).padStart(2, '0')}</span>
              <span className="t-mono" style={{ fontSize: 12 }}>
                {e.at}
                <br />
                <span className="c-ash">{e.actor}</span>
              </span>
              <span>
                <span className="t-mono" style={{ fontSize: 13, fontWeight: 600, color: e.event.includes('reject') ? 'var(--signal)' : e.event.includes('mismatch') || e.event.includes('contradiction') ? 'var(--sodium)' : undefined }}>
                  {e.event}
                </span>
                <br />
                <span className="c-ash" style={{ fontSize: 13 }}>
                  {tamper && i === brokenAt ? 'record 47 INT-AMT 10.49 = 10.49' : e.detail}
                </span>
              </span>
              <span className="hash hide-sm">
                <span className="c-ash">prev </span>
                {e.prev.slice(0, 24)}…
                <br />
                <span className="c-ash">hash </span>
                {checked ? <Scramble text={bad ? 'MISMATCH · recomputed hash differs' : e.hash.slice(0, 40) + '…'} duration={240} /> : e.hash.slice(0, 40) + '…'}
              </span>
            </motion.div>
          );
        })}
      </div>
      {verified === events.length - 1 && (
        <motion.div
          initial={{ opacity: 0, y: 20 }}
          animate={{ opacity: 1, y: 0 }}
          className="t-big"
          style={{ marginTop: 26, color: brokenAt >= 0 ? 'var(--signal)' : 'var(--phosphor)' }}
        >
          {brokenAt >= 0
            ? `Chain broken at event ${brokenAt + 1}. Every later hash is invalid.`
            : `${events.length} events · chain intact`}
        </motion.div>
      )}
    </div>
  );
}
