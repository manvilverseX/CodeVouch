'use client';

import { motion } from 'framer-motion';
import { useEffect, useState, type ReactNode } from 'react';
import { FEATURE_STATUS, FEATURE_STATUS_LABEL, type FeatureId } from '@/data/feature-status';
import type { CaseError } from '@/lib/case-data';

/** Status label, read from the one register so a feature is never described two ways. */
export function StatusFlag({ feature }: { feature: FeatureId }) {
  const entry = FEATURE_STATUS[feature];
  return (
    <span className={`flag ${entry.status}`} title={entry.note}>
      {FEATURE_STATUS_LABEL[entry.status]}
    </span>
  );
}

export function StatusNote({ feature }: { feature: FeatureId }) {
  return (
    <p className="c-ash" style={{ margin: '8px 0', fontSize: 13 }}>
      <StatusFlag feature={feature} /> {FEATURE_STATUS[feature].note}
    </p>
  );
}

/** A screen with nothing to show yet. */
export function EmptyCase({ title, children }: { title: string; children: ReactNode }) {
  return (
    <motion.div
      className="panel corners"
      style={{ padding: 40, textAlign: 'center' }}
      initial={{ opacity: 0, scale: 0.96 }}
      animate={{ opacity: 1, scale: 1 }}
    >
      <div className="t-big">{title}</div>
      <div className="t-note" style={{ margin: '14px auto 0', maxWidth: 560 }}>
        {children}
      </div>
    </motion.div>
  );
}

const backoff = (attempt: number) => Math.min(16, Math.max(2, 2 ** Math.max(0, attempt - 1)));

/** What failed, and the way back. Counts down to a retry only when the backend said it is safe. */
export function ErrorNotice({
  error,
  busy,
  faultActive,
  onRetry,
  onClearFault,
  onDismiss,
}: {
  error: CaseError;
  busy: boolean;
  faultActive: boolean;
  onRetry: () => void;
  onClearFault: () => void;
  onDismiss: () => void;
}) {
  // A dropped connection may have left the run going, so only the user may repeat that.
  const canCount = error.retryable && error.status > 0;
  const [paused, setPaused] = useState(false);
  const [left, setLeft] = useState(backoff(error.attempt));

  useEffect(() => setLeft(backoff(error.attempt)), [error]);
  useEffect(() => {
    if (!canCount || paused || busy) return;
    if (left <= 0) {
      onRetry();
      return;
    }
    const id = window.setTimeout(() => setLeft((s) => s - 1), 1000);
    return () => window.clearTimeout(id);
  }, [canCount, paused, busy, left, onRetry]);

  return (
    <div className={`notice ${error.retryable ? 'warn' : ''}`} role="alert">
      <div>
        <div className="t-tag">
          {error.status > 0 ? `HTTP ${error.status}` : 'No response'} · {error.code} · attempt {error.attempt}
        </div>
        <div style={{ marginTop: 4 }}>{error.message}</div>
        {canCount && (
          <div className="t-mono c-so" style={{ fontSize: 12, marginTop: 4 }}>
            {paused ? 'Automatic retry paused' : `Retrying in ${Math.max(0, left)}s`}
          </div>
        )}
      </div>
      <div style={{ display: 'flex', gap: 10, flexWrap: 'wrap' }}>
        {canCount && (
          <button className="btn ghost" onClick={() => setPaused((p) => !p)}>
            {paused ? 'Resume timer' : 'Pause'}
          </button>
        )}
        {error.retryable && (
          <button className="btn" onClick={onRetry} disabled={busy}>
            Retry now
          </button>
        )}
        {faultActive && error.retryable && (
          <button className="btn solid" onClick={onClearFault} disabled={busy}>
            Clear fault &amp; retry
          </button>
        )}
        <button className="btn ghost" onClick={onDismiss}>
          Dismiss
        </button>
      </div>
    </div>
  );
}
