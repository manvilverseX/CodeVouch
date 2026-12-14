'use client';

import { useId, useState, type FormEvent } from 'react';
import type { CaseController } from '@/hooks/useCase';
import { maskApiKey } from '@/lib/api-key';

/** Where a visitor adds their own Gemini key. `bare` leaves out the frame, for use inside a dialog. */
export default function ApiKeyPanel({ c, bare = false }: { c: CaseController; bare?: boolean }) {
  const id = useId();
  const [draft, setDraft] = useState('');
  const [checking, setChecking] = useState(false);
  const [problem, setProblem] = useState<string | null>(null);

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    if (!draft.trim() || checking) return;
    setChecking(true);
    setProblem(null);
    const failed = await c.addApiKey(draft);
    setChecking(false);
    setProblem(failed);
    if (!failed) setDraft('');
  };

  return (
    <section className={bare ? 'key-panel' : 'key-panel panel corners'} aria-labelledby={`${id}-title`}>
      <div>
        <h2 id={`${id}-title`} className="t-big" style={{ margin: 0, fontSize: 'clamp(1.4rem, 2vw, 2rem)' }}>
          Your Gemini API key
        </h2>
        <p className="c-ash" style={{ margin: '8px 0 0', fontSize: 14, maxWidth: 520 }}>
          {!c.health
            ? c.healthChecked
              ? 'The server is not answering, so a live run cannot start now.'
              : 'Checking the server. It can take up to a minute to wake up.'
            : c.keyRequired
              ? 'You can look around without a key: you are seeing saved results from real runs. Only a new live run needs your key, and Google bills it to your account.'
              : 'Optional. This server has its own key. Add yours to use it instead.'}
        </p>
      </div>

      {c.apiKey ? (
        <div className="key-row">
          <span className="t-mono c-ph" role="status">
            ✓ Key {maskApiKey(c.apiKey)} is ready
          </span>
          <button type="button" className="btn ghost" onClick={c.removeApiKey} disabled={c.executing}>
            Remove key
          </button>
        </div>
      ) : (
        <form onSubmit={submit}>
          <label className="t-tag" htmlFor={`${id}-key`}>
            Paste your key
          </label>
          <div className="key-row">
            <input
              id={`${id}-key`}
              className="field"
              type="password"
              autoComplete="off"
              spellCheck={false}
              value={draft}
              onChange={(e) => setDraft(e.target.value)}
              aria-invalid={problem !== null}
              aria-describedby={`${id}-help`}
            />
            <button type="submit" className="btn solid" disabled={!draft.trim() || checking}>
              {checking ? 'Checking…' : 'Use this key'}
            </button>
          </div>
          {problem && (
            <p role="alert" className="c-so" style={{ margin: '10px 0 0', fontSize: 14 }}>
              {problem}
            </p>
          )}
        </form>
      )}

      <p id={`${id}-help`} className="c-ash" style={{ margin: 0, fontSize: 13 }}>
        The key stays in this browser tab and is forgotten when you close it. It passes through our server to Google
        during a run and is never saved or logged.{' '}
        <a className="c-ph" href="https://aistudio.google.com/apikey" target="_blank" rel="noreferrer">
          Get a key from Google AI Studio ↗
        </a>
      </p>
    </section>
  );
}
