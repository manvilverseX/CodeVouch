'use client';

import dynamic from 'next/dynamic';
import { Component, useEffect, useRef, useState, type ReactNode } from 'react';
import type { Formation } from '@/components/PunchCardField';

const PunchCardField = dynamic(() => import('@/components/PunchCardField'), { ssr: false });

const FIELD_QUERY =
  '(min-width: 768px) and (pointer: fine) and (prefers-reduced-motion: no-preference)';

function hasWebGl2(): boolean {
  try {
    const gl = document.createElement('canvas').getContext('webgl2');
    gl?.getExtension('WEBGL_lose_context')?.loseContext();
    return gl !== null;
  } catch {
    return false;
  }
}

/** A failed background must never take the evidence down with it. */
class FieldBoundary extends Component<{ children: ReactNode }, { failed: boolean }> {
  state = { failed: false };

  static getDerivedStateFromError() {
    return { failed: true };
  }

  render() {
    return this.state.failed ? null : this.props.children;
  }
}

/** Measuring crosshair that trails the normal cursor, which stays visible. */
function Reticle() {
  const ref = useRef<HTMLDivElement>(null);
  const coords = useRef<HTMLSpanElement>(null);

  useEffect(() => {
    let x = 0;
    let y = 0;
    let cx = 0;
    let cy = 0;
    let raf = 0;
    let placed = false;

    const loop = () => {
      cx += (x - cx) * 0.25;
      cy += (y - cy) * 0.25;
      if (ref.current) {
        ref.current.style.transform = `translate3d(${cx}px, ${cy}px, 0)`;
      }
      raf = Math.abs(x - cx) + Math.abs(y - cy) > 0.1 ? requestAnimationFrame(loop) : 0;
    };
    const onMove = (event: PointerEvent) => {
      x = event.clientX;
      y = event.clientY;
      if (!placed) {
        cx = x;
        cy = y;
        placed = true;
      }
      const target = event.target instanceof Element ? event.target : null;
      const typing = target?.closest('input, textarea, select, .monaco-editor');
      ref.current?.classList.toggle('is-on', !typing);
      ref.current?.classList.toggle('is-hot', Boolean(target?.closest('button, a')));
      if (coords.current) {
        coords.current.textContent = `X${String(Math.round(x)).padStart(4, '0')} Y${String(
          Math.round(y),
        ).padStart(4, '0')}`;
      }
      if (!raf) {
        raf = requestAnimationFrame(loop);
      }
    };
    const onLeave = () => ref.current?.classList.remove('is-on');

    window.addEventListener('pointermove', onMove, { passive: true });
    document.documentElement.addEventListener('pointerleave', onLeave);
    return () => {
      window.removeEventListener('pointermove', onMove);
      document.documentElement.removeEventListener('pointerleave', onLeave);
      cancelAnimationFrame(raf);
    };
  }, []);

  return (
    <div className="cv-reticle" ref={ref} aria-hidden="true">
      <div className="cv-reticle-ring" />
      <span className="cv-reticle-coords" ref={coords} />
    </div>
  );
}

/**
 * Decorative layer around the console: 3D punch cards, vignette, scan lines, grain, reticle.
 * Without WebGL, on small or touch screens, or with reduced motion, the static grid remains.
 */
export function Atmosphere({ formation, accent }: { formation: Formation; accent?: boolean }) {
  const [enabled, setEnabled] = useState(false);
  const [webGl, setWebGl] = useState(false);

  useEffect(() => {
    const query = window.matchMedia(FIELD_QUERY);
    const update = () => setEnabled(query.matches);
    setWebGl(hasWebGl2());
    update();
    query.addEventListener('change', update);
    return () => query.removeEventListener('change', update);
  }, []);

  return (
    <>
      {enabled && webGl && (
        <FieldBoundary>
          <PunchCardField formation={formation} accent={accent} />
        </FieldBoundary>
      )}
      <div className="cv-vignette" aria-hidden="true" />
      <div className="cv-scan" aria-hidden="true" />
      <div className="cv-grain" aria-hidden="true" />
      {enabled && <Reticle />}
    </>
  );
}

export default Atmosphere;
