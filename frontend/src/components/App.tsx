'use client';

import { useCallback, useEffect, useRef, useState } from 'react';
import Background from './Background';
import { ErrorNotice } from './bits';
import type { Formation } from './Field3D';
import { Reticle } from './fx';
import ViewTransition from './ViewTransition';
import Baseline from './views/Baseline';
import Intake from './views/Intake';
import Ledger from './views/Ledger';
import Review from './views/Review';
import Run from './views/Run';
import Trace from './views/Trace';
import { useCase } from '@/hooks/useCase';
import { getApiBaseUrl } from '@/lib/api-config';
import { modelName, type SourceTarget } from '@/lib/case-data';

export type View = 'intake' | 'run' | 'trace' | 'review' | 'baseline' | 'ledger';

const VIEWS: { id: View; label: string; formation: Formation }[] = [
  { id: 'intake', label: 'Intake', formation: 'cards' },
  { id: 'run', label: 'Run', formation: 'helix' },
  { id: 'trace', label: 'Trace', formation: 'split' },
  { id: 'review', label: 'Review', formation: 'deck' },
  { id: 'baseline', label: 'Baseline', formation: 'towers' },
  { id: 'ledger', label: 'Ledger', formation: 'ring' },
];

export default function App() {
  const [view, setView] = useState<View>('intake');
  const c = useCase();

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

  const idx = VIEWS.findIndex((v) => v.id === view);

  // keyboard: [ and ] walk the chain
  useEffect(() => {
    const k = (e: KeyboardEvent) => {
      if ((e.target as HTMLElement).closest('textarea, input, select, .monaco-editor, [role="dialog"]')) return;
      if (e.key === ']' && idx < VIEWS.length - 1) go(VIEWS[idx + 1].id);
      if (e.key === '[' && idx > 0) go(VIEWS[idx - 1].id);
    };
    window.addEventListener('keydown', k);
    return () => window.removeEventListener('keydown', k);
  }, [idx, go]);

  // Which runs have already played their reveal, so coming back to Run does not replay it.
  const played = useRef(new Set<string>());

  const [target, setTarget] = useState<SourceTarget | null>(null);
  const runId = c.run?.run_id ?? null;
  useEffect(() => setTarget(null), [runId, c.module]);
  const showSource = useCallback(
    (t: SourceTarget) => {
      setTarget(t);
      go('trace');
    },
    [go],
  );

  const reviewed = c.changes.filter((x) => ['accepted', 'rejected'].includes(x.state)).length;
  const degraded = c.health?.status === 'degraded';
  const services = Object.entries(c.health?.services ?? {}).map(([k, v]) => `${k}: ${v}`);
  const model = modelName(c.run?.token_ledger?.[0]);

  const screen = () => {
    switch (view) {
      case 'intake':
        return <Intake c={c} onOpen={() => go('run')} />;
      case 'run':
        return <Run c={c} played={played.current} onNext={() => go('trace')} onSource={showSource} />;
      case 'trace':
        return <Trace c={c} target={target} setTarget={setTarget} onNext={() => go('review')} />;
      case 'review':
        return <Review c={c} onNext={() => go('baseline')} onSource={showSource} />;
      case 'baseline':
        return (
          <Baseline
            c={c}
            onNext={() => go('ledger')}
            onOpenRun={(r) => {
              c.openRun(r);
              go('run');
            }}
          />
        );
      case 'ledger':
        return <Ledger c={c} />;
    }
  };

  // The server can be up while the visitor has no Gemini key, so the badge says which one is missing.
  const needsKey = c.keyRequired && !c.apiKey;

  return (
    <>
      <Background formation={VIEWS[idx].formation} accent={view === 'trace' ? 1 : 0} />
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
        <span className="t-tag hide-narrow" style={{ color: 'var(--dim)' }}>
          / {VIEWS[idx].label}
        </span>
        <div className="meta-strip">
          <div>
            <span className="t-tag">Run</span>
            <b>{runId ? `${runId.slice(0, 8)}…` : 'none'}</b>
          </div>
          <div>
            <span className="t-tag">Module</span>
            <b>{c.module}</b>
          </div>
          <div className="hide-md">
            <span className="t-tag">Run date</span>
            <b>{c.run ? c.run.created_at.slice(0, 10).replace(/-/g, '') : '—'}</b>
          </div>
          <div className="hide-md">
            <span className="t-tag">Reviewed</span>
            <b>
              {reviewed}/{c.changes.length}
            </b>
          </div>
          <div className="hide-md">
            <span className="t-tag">Model</span>
            <b>{model ?? '—'}</b>
          </div>
        </div>
        <span
          className={`pill-mock ${c.health && !degraded && !needsKey ? 'pill-live' : ''}`}
          role="status"
          title={c.healthChecked ? [getApiBaseUrl(), ...services].join('\n') : undefined}
        >
          {degraded
            ? 'Service down'
            : !c.health
              ? c.healthChecked
                ? 'Server offline'
                : 'Checking server'
              : needsKey
                ? 'Saved runs · no key'
                : c.keyRequired
                  ? 'Your key is ready'
                  : 'Server online'}
        </span>
      </header>

      <main className="shell">
        <ViewTransition viewKey={view}>
          {c.error && (
            <div style={{ padding: 'clamp(24px, 4vw, 56px) clamp(24px, 4vw, 56px) 0', marginBottom: -24 }}>
              <ErrorNotice
                error={c.error}
                busy={c.executing}
                faultActive={c.faultMode !== null}
                onRetry={c.retry}
                onClearFault={() => {
                  c.setFaultMode(null);
                  c.retry(null);
                }}
                onDismiss={c.dismissError}
              />
            </div>
          )}
          {screen()}
        </ViewTransition>
      </main>
    </>
  );
}
