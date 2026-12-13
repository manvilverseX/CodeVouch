'use client';

import dynamic from 'next/dynamic';
import { Component, useEffect, useState, type ReactNode } from 'react';
import type { Formation } from './Field3D';

const Field3D = dynamic(() => import('./Field3D'), { ssr: false });

function FieldError({ reason }: { reason: string }) {
  useEffect(() => {
    console.error(`3D background failed: ${reason}`);
  }, [reason]);
  return (
    <div className="field-error" role="alert">
      <b className="c-si">3D background is not running.</b> {reason} The rest of the app still works.
    </div>
  );
}

class FieldBoundary extends Component<{ children: ReactNode }, { reason: string | null }> {
  state = { reason: null as string | null };
  static getDerivedStateFromError(err: unknown) {
    return { reason: err instanceof Error ? err.message : String(err) };
  }
  render() {
    return this.state.reason === null ? this.props.children : <FieldError reason={this.state.reason} />;
  }
}

function hasWebGL(): boolean {
  try {
    const gl = document.createElement('canvas').getContext('webgl2');
    gl?.getExtension('WEBGL_lose_context')?.loseContext();
    return Boolean(gl);
  } catch {
    return false;
  }
}

/** The punch-card field. If it cannot run, it says so on screen instead of rendering nothing. */
export default function Background({ formation, accent }: { formation: Formation; accent: number }) {
  const [supported, setSupported] = useState<boolean | null>(null);
  useEffect(() => setSupported(hasWebGL()), []);

  if (supported === null) return null;
  if (!supported) return <FieldError reason="This browser has no WebGL 2 available." />;
  return (
    <FieldBoundary>
      <Field3D formation={formation} accent={accent} />
    </FieldBoundary>
  );
}
