'use client';

import dynamic from 'next/dynamic';
import { AnimatePresence, motion } from 'framer-motion';
import { useCallback, useEffect, useMemo, useState } from 'react';
import { Reticle } from './fx';
import type { Formation } from './Field3D';
import { AS_OF, CHANGES, LEDGER, RUN_ID, fakeHash } from '@/lib/mock';
import type { ChangeUnit, LedgerEvent, Module, ReviewState } from '@/lib/types';
import Landing from './views/Landing';
import Pipeline from './views/Pipeline';
import Evidence from './views/Evidence';
import Review from './views/Review';
import Showdown from './views/Showdown';
import Ledger from './views/Ledger';

const Field3D = dynamic(() => import('./Field3D'), { ssr: false });

export type View = 'intake' | 'run' | 'trace' | 'review' | 'baseline' | 'ledger';

const VIEWS: { id: View; label: string; formation: Formation }[] = [
  { id: 'intake', label: 'Intake', formation: 'cards' },
  { id: 'run', label: 'Run', formation: 'helix' },
  { id: 'trace', label: 'Trace', formation: 'split' },
  { id: 'review', label: 'Review', formation: 'deck' },
  { id: 'baseline', label: 'Baseline', formation: 'towers' },
  { id: 'ledger', label: 'Ledger', formation: 'ring' },
];

export interface CaseState {
  module: Module;
  stagesDone: number; // 0..3
  changes: ChangeUnit[];
  ledger: LedgerEvent[];
}

export default function App() {
  const [view, setView] = useState<View>('intake');
  const [cs, setCs] = useState<CaseState>({ module: 'INTCALC', stagesDone: 0, changes: CHANGES, ledger: LEDGER });

  // hash routing (#trace etc.) so each screen can be linked
  useEffect(() => {
    const read = () => {
      const h = window.location.hash.replace('#', '') as View;
      if (VIEWS.some((v) => v.id === h)) setView(h);
    };
    read();
    window.addEventListener('hashchange', read);
    return () => window.removeEventListener('hashchange', read);
  }, []);

  const go = useCallback((v: View) => {
    setView(v);
    if (window.location.hash !== `#${v}`) history.replaceState(null, '', `#${v}`);
    window.scrollTo({ top: 0, behavior: 'instant' as ScrollBehavior });
  }, []);

  const appendLedger = useCallback((actor: string, event: string, detail: string) => {
    setCs((s) => {
      const last = s.ledger[s.ledger.length - 1];
      const at = new Date().toTimeString().slice(0, 8);
      const body = { at, actor, event, detail };
      const hash = fakeHash(last.hash + JSON.stringify(body));
      return { ...s, ledger: [...s.ledger, { ...body, seq: last.seq + 1, prev: last.hash, hash }] };
    });
  }, []);

  const review = useCallback(
    (id: string, state: ReviewState, detail: string, javaSnippet?: string) => {
      setCs((s) => ({
        ...s,
        changes: s.changes.map((c) => (c.id === id ? { ...c, state, javaSnippet: javaSnippet ?? c.javaSnippet } : c)),
      }));
      appendLedger('suhas', `review.${state}`, `${id} · ${detail}`);
    },
    [appendLedger],
  );

  const idx = VIEWS.findIndex((v) => v.id === view);
  const formation = VIEWS[idx].formation;
  const reviewed = cs.changes.filter((c) => ['accepted', 'rechecked', 'rejected'].includes(c.state)).length;

  // keyboard: [ and ] walk the chain
  useEffect(() => {
    const k = (e: KeyboardEvent) => {
      if ((e.target as HTMLElement).closest('textarea, input, .monaco-editor')) return;
      if (e.key === ']' && idx < VIEWS.length - 1) go(VIEWS[idx + 1].id);
      if (e.key === '[' && idx > 0) go(VIEWS[idx - 1].id);
    };
    window.addEventListener('keydown', k);
    return () => window.removeEventListener('keydown', k);
  }, [idx, go]);

  const content = useMemo(() => {
    switch (view) {
      case 'intake':
        return <Landing module={cs.module} setModule={(m) => setCs((s) => ({ ...s, module: m }))} onOpen={() => go('run')} />;
      case 'run':
        return (
          <Pipeline
            module={cs.module}
            stagesDone={cs.stagesDone}
            setStagesDone={(n) => setCs((s) => ({ ...s, stagesDone: Math.max(s.stagesDone, n) }))}
            onNext={() => go('trace')}
          />
        );
      case 'trace':
        return <Evidence onNext={() => go('review')} />;
      case 'review':
        return <Review changes={cs.changes} review={review} onNext={() => go('baseline')} />;
      case 'baseline':
        return <Showdown onNext={() => go('ledger')} />;
      case 'ledger':
        return <Ledger events={cs.ledger} />;
    }
  }, [view, cs, go, review]);

  return (
    <>
      <Field3D formation={formation} accent={view === 'trace' ? 1 : 0} />
      <div className="vignette" />
      <div className="scan" />
      <div className="grain" />
      <Reticle />

      <nav className="rail" aria-label="Chain of custody">
        <div className="rail-logo" title="CodeVouch">
          CV
        </div>
        <div className="rail-chain">
          <div className="rail-fill" style={{ height: `calc(${(idx / (VIEWS.length - 1)) * 100}% - ${idx === 0 ? 0 : 36}px)` }} />
          {VIEWS.map((v, i) => (
            <button
              key={v.id}
              className={`rail-node ${i < idx ? 'done' : ''} ${i === idx ? 'active' : ''}`}
              onClick={() => go(v.id)}
              aria-current={i === idx ? 'page' : undefined}
            >
              <span className="dot" />
              <span className="lbl">{v.label}</span>
            </button>
          ))}
        </div>
        <div className="rail-foot">[ ] to walk the chain</div>
      </nav>

      <header className="topbar">
        <div className="wordmark">
          Code<i>Vouch</i>
        </div>
        <span className="t-tag" style={{ color: 'var(--dim)' }}>
          / {VIEWS[idx].label}
        </span>
        <div className="meta-strip">
          <div>
            <span className="t-tag">Run</span>
            <b>{RUN_ID.slice(0, 8)}…</b>
          </div>
          <div>
            <span className="t-tag">Module</span>
            <b>{cs.module}</b>
          </div>
          <div className="hide-md">
            <span className="t-tag">As of</span>
            <b>{AS_OF}</b>
          </div>
          <div className="hide-md">
            <span className="t-tag">Reviewed</span>
            <b>
              {reviewed}/{cs.changes.length}
            </b>
          </div>
          <div className="hide-md">
            <span className="t-tag">Model</span>
            <b>gemini · T=0</b>
          </div>
        </div>
        <span className="pill-mock">Mock data</span>
      </header>

      <main className="shell">
        <AnimatePresence mode="wait">
          <motion.div
            key={view}
            initial={{ opacity: 0, filter: 'blur(14px)', clipPath: 'inset(0 0 100% 0)' }}
            animate={{ opacity: 1, filter: 'blur(0px)', clipPath: 'inset(0 0 0% 0)' }}
            exit={{ opacity: 0, filter: 'blur(10px)', clipPath: 'inset(100% 0 0 0)' }}
            transition={{ duration: 0.7, ease: [0.7, 0, 0.2, 1] }}
          >
            {content}
          </motion.div>
        </AnimatePresence>
      </main>
    </>
  );
}
