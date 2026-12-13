'use client';

import { motion } from 'framer-motion';
import { useEffect, useMemo, useRef, useState } from 'react';
import { EmptyCase } from '../bits';
import { Scramble } from '../fx';
import type { CaseController } from '@/hooks/useCase';
import type { AuditEvent } from '@/lib/api-types';
import { plural } from '@/lib/format';
import { canHash, recomputeChain } from '@/lib/ledger-hash';

/** One readable line out of an event's payload. */
function detail(e: AuditEvent): string {
  const p = e.payload ?? {};
  const list = (v: unknown) => (Array.isArray(v) ? v.length : 0);
  switch (e.event_type) {
    case 'stage1_completed':
      return `${p.rule_count} rules · ${list(p.injection_flags)} injection flags · ${p.served_model ?? p.model}`;
    case 'stage2_completed':
      return `${p.passed_cases} of ${p.fixture_count} predictions matched COBOL · ${plural(Number(p.mismatch_count), 'field')} predicted wrongly`;
    case 'stage3_completed':
      return `${plural(Number(p.change_count), 'change')} · ${plural(Number(p.repair_attempts), 'repair')} · ${p.repair_status ?? 'no repair status'} · evidence ${p.evidence_valid ? 'valid' : 'not valid'}`;
    case 'run_failed':
      return `${p.error_code} · ${p.message}`;
    default: {
      if (!e.event_type.startsWith('change_')) return Object.keys(p).slice(0, 4).join(' · ') || 'no payload';
      return `${p.change_id} → ${p.state}${p.reason ? ` · reason: ${p.reason}` : ''}`;
    }
  }
}

/** Alters one fact in one event. Runs on the browser's copy only; nothing is sent. */
function tamperWith(events: AuditEvent[], at: number): AuditEvent[] {
  return events.map((e, i) => {
    if (i !== at) return e;
    const p = { ...(e.payload ?? {}) };
    if ('mismatch_count' in p) {
      p.passed_cases = p.fixture_count;
      p.mismatch_count = 0;
    } else if ('evidence_valid' in p) p.evidence_valid = !p.evidence_valid;
    else p.tampered = true;
    return { ...e, payload: p };
  });
}

export default function Ledger({ c }: { c: CaseController }) {
  const { audit, auditState, run } = c;
  const [verified, setVerified] = useState(-1);
  const [tamper, setTamper] = useState(false);
  const [running, setRunning] = useState(false);
  const [hashes, setHashes] = useState<string[]>([]);
  const timers = useRef<ReturnType<typeof setTimeout>[]>([]);

  const stored = useMemo(() => audit?.events ?? [], [audit]);
  const tamperAt = Math.max(0, Math.min(stored.findIndex((e) => e.event_type === 'stage2_completed'), stored.length - 1));
  const events = useMemo(() => (tamper ? tamperWith(stored, tamperAt) : stored), [stored, tamper, tamperAt]);

  useEffect(() => () => timers.current.forEach(clearTimeout), []);
  const runId = run?.run_id;
  useEffect(() => {
    timers.current.forEach(clearTimeout);
    setVerified(-1);
    setTamper(false);
    setRunning(false);
  }, [runId]);

  const verify = async () => {
    setRunning(true);
    setVerified(-1);
    // The backend re-checks the stored chain on every read; the browser then hashes what it got.
    const trail = await c.reloadAudit();
    if (!trail) {
      setRunning(false);
      return;
    }
    const list = tamper ? tamperWith(trail.events, tamperAt) : trail.events;
    setHashes(await recomputeChain(list));
    timers.current = list.map((_, i) =>
      setTimeout(() => {
        setVerified(i);
        if (i === list.length - 1) setRunning(false);
      }, 260 * (i + 1)),
    );
  };

  const isBad = (i: number) => hashes[i] !== undefined && hashes[i] !== events[i]?.event_hash;
  const brokenAt = events.findIndex((_, i) => isBad(i));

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
        {stored.length > 0 && (
          <div style={{ display: 'grid', gap: 10, justifyItems: 'end' }}>
            <div style={{ display: 'flex', gap: 12, flexWrap: 'wrap' }}>
              <button
                className="btn ghost"
                disabled={running}
                onClick={() => {
                  setTamper((t) => !t);
                  setVerified(-1);
                }}
                style={tamper ? { borderColor: 'var(--signal)', color: 'var(--signal)' } : undefined}
              >
                {tamper ? '✕ Undo tamper' : 'Simulate tamper'}
              </button>
              <button className="btn solid" onClick={() => void verify()} disabled={running || !canHash()}>
                {running ? 'Walking chain…' : 'Verify chain'}
              </button>
            </div>
            <span className={tamper ? 'c-si' : 'c-ash'} style={{ fontSize: 13 }}>
              {!canHash()
                ? 'This browser can only recompute hashes on localhost or https.'
                : tamper
                  ? 'One event is altered in this browser only. The stored ledger is untouched.'
                  : `Backend check on last read: ${audit?.verified ? 'chain intact' : audit?.tamper_detail ?? 'failed'}`}
            </span>
          </div>
        )}
      </div>

      {stored.length === 0 ? (
        <EmptyCase title={!run ? `No ${c.module} run open` : auditState === 'loading' ? 'Reading the ledger…' : 'No events yet'}>
          {!run
            ? 'Open a saved run on Baseline, or start one on Run.'
            : auditState === 'loading'
              ? 'Fetching the audit events for this run.'
              : 'The backend has no audit events for this run.'}
        </EmptyCase>
      ) : (
        <div className="ledger">
          {events.map((e, i) => {
            const checked = i <= verified;
            const bad = checked && isBad(i);
            const when = new Date(e.timestamp);
            return (
              <motion.div
                key={e.event_hash}
                className={`block ${checked && !bad ? 'ok' : ''} ${bad ? 'tampered' : ''}`}
                initial={{ opacity: 0, x: -40, rotateX: -60 }}
                animate={{ opacity: 1, x: 0, rotateX: 0 }}
                transition={{ delay: i * 0.06, duration: 0.6 }}
              >
                <span className="seq">{String((e.seq ?? i) + 1).padStart(2, '0')}</span>
                <span className="t-mono" style={{ fontSize: 12 }} title={e.timestamp}>
                  {when.toTimeString().slice(0, 8)}
                  <br />
                  <span className="c-ash">{e.event_type.startsWith('change_') ? 'reviewer' : e.event_type.split('_')[0]}</span>
                </span>
                <span>
                  <span
                    className="t-mono"
                    style={{
                      fontSize: 13,
                      fontWeight: 600,
                      color: e.event_type.includes('reject')
                        ? 'var(--signal)'
                        : Number(e.payload?.mismatch_count) > 0 || e.payload?.evidence_valid === false
                          ? 'var(--sodium)'
                          : undefined,
                    }}
                  >
                    {e.event_type}
                  </span>
                  <br />
                  <span className={tamper && i === tamperAt ? 'c-si' : 'c-ash'} style={{ fontSize: 13 }}>
                    {detail(e)}
                  </span>
                </span>
                <span className="hash hide-sm">
                  <span className="c-ash">prev </span>
                  {e.prev_hash.slice(0, 24)}…
                  <br />
                  <span className="c-ash">hash </span>
                  {checked ? <Scramble text={bad ? 'MISMATCH · recomputed hash differs' : e.event_hash.slice(0, 40) + '…'} duration={240} /> : e.event_hash.slice(0, 40) + '…'}
                </span>
              </motion.div>
            );
          })}
        </div>
      )}
      {events.length > 0 && verified === events.length - 1 && (
        <motion.div
          initial={{ opacity: 0, y: 20 }}
          animate={{ opacity: 1, y: 0 }}
          className="t-big"
          role="status"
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
