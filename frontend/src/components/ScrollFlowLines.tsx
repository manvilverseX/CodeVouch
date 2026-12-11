'use client';

import { useEffect, useRef, useState } from 'react';

interface FlowStreamSpec {
  id: string;
  baseY: number;
  amp: number;
  phase: number;
  speed: number;
  opacity: number;
  width: number;
  dashed?: string;
}

const FLOW_STREAMS: FlowStreamSpec[] = [
  { id: 'stream-1', baseY: 160, amp: 55, phase: 0.0, speed: 0.28, opacity: 0.16, width: 1.3 },
  { id: 'stream-2', baseY: 230, amp: 70, phase: 1.1, speed: 0.36, opacity: 0.11, width: 1.0, dashed: '6 10' },
  { id: 'stream-3', baseY: 360, amp: 65, phase: 2.2, speed: -0.24, opacity: 0.18, width: 1.4 },
  { id: 'stream-4', baseY: 450, amp: 80, phase: 0.7, speed: 0.42, opacity: 0.12, width: 1.0, dashed: '10 14' },
  { id: 'stream-5', baseY: 590, amp: 60, phase: 1.8, speed: -0.32, opacity: 0.15, width: 1.2 },
  { id: 'stream-6', baseY: 710, amp: 75, phase: 2.9, speed: 0.3, opacity: 0.14, width: 1.1, dashed: '4 12' },
  { id: 'stream-7', baseY: 820, amp: 50, phase: 0.4, speed: -0.26, opacity: 0.11, width: 1.0 },
];

function buildWavePath(spec: FlowStreamSpec, scrollPx: number): string {
  const shift = (scrollPx * spec.speed) / 140;
  const p0 = spec.baseY + Math.sin(spec.phase + shift) * spec.amp;
  const p1 = spec.baseY + Math.cos(spec.phase + shift * 1.15 + 1.2) * (spec.amp * 1.15);
  const p2 = spec.baseY + Math.sin(spec.phase + shift * 0.9 + 2.4) * spec.amp;
  const p3 = spec.baseY + Math.cos(spec.phase + shift * 1.05 + 3.6) * (spec.amp * 0.9);
  const p4 = spec.baseY + Math.sin(spec.phase + shift + 4.8) * spec.amp;

  return `M -80 ${p0.toFixed(1)} C 240 ${p1.toFixed(1)}, 480 ${p2.toFixed(1)}, 740 ${p3.toFixed(1)} S 1220 ${p4.toFixed(1)}, 1520 ${p0.toFixed(1)}`;
}

/**
 * Scroll-reactive architectural flow lines rendered behind page content.
 * Smoothly interpolates `window.scrollY` via `requestAnimationFrame` so curves
 * drift and dashed tracer paths stream cleanly as the user scrolls.
 */
export function ScrollFlowLines() {
  const [smoothScroll, setSmoothScroll] = useState(0);
  const targetScrollRef = useRef(0);
  const currentScrollRef = useRef(0);
  const rafRef = useRef<number | null>(null);

  useEffect(() => {
    if (typeof window === 'undefined') {
      return;
    }

    const reducedMotion = window.matchMedia?.('(prefers-reduced-motion: reduce)').matches;
    targetScrollRef.current = window.scrollY;
    currentScrollRef.current = window.scrollY;
    setSmoothScroll(window.scrollY);

    if (reducedMotion) {
      return;
    }

    const tick = () => {
      const diff = targetScrollRef.current - currentScrollRef.current;
      if (Math.abs(diff) > 0.25) {
        currentScrollRef.current += diff * 0.12;
        setSmoothScroll(currentScrollRef.current);
        rafRef.current = window.requestAnimationFrame(tick);
      } else {
        currentScrollRef.current = targetScrollRef.current;
        setSmoothScroll(currentScrollRef.current);
        rafRef.current = null;
      }
    };

    const handleScroll = () => {
      targetScrollRef.current = window.scrollY;
      if (rafRef.current === null) {
        rafRef.current = window.requestAnimationFrame(tick);
      }
    };

    window.addEventListener('scroll', handleScroll, { passive: true });
    return () => {
      window.removeEventListener('scroll', handleScroll);
      if (rafRef.current !== null) {
        window.cancelAnimationFrame(rafRef.current);
      }
    };
  }, []);

  const verticalDrift = -(smoothScroll * 0.08) % 120;

  return (
    <div
      aria-hidden="true"
      className="pointer-events-none fixed inset-0 z-[1] overflow-hidden"
    >
      <svg
        className="h-[120%] w-full transition-transform duration-75 ease-out"
        style={{ transform: `translate3d(0, ${verticalDrift.toFixed(1)}px, 0)` }}
        preserveAspectRatio="none"
        viewBox="0 0 1440 900"
      >
        <defs>
          <linearGradient id="cv-flow-fade" x1="0%" y1="0%" x2="100%" y2="0%">
            <stop offset="0%" stopColor="#F5DABF" stopOpacity="0" />
            <stop offset="18%" stopColor="#F5DABF" stopOpacity="1" />
            <stop offset="82%" stopColor="#F5DABF" stopOpacity="1" />
            <stop offset="100%" stopColor="#F5DABF" stopOpacity="0" />
          </linearGradient>
        </defs>

        {FLOW_STREAMS.map((spec) => (
          <path
            key={spec.id}
            d={buildWavePath(spec, smoothScroll)}
            fill="none"
            stroke="url(#cv-flow-fade)"
            strokeOpacity={spec.opacity}
            strokeWidth={spec.width}
            strokeDasharray={spec.dashed}
            strokeDashoffset={
              spec.dashed ? -((smoothScroll * spec.speed * 0.65) % 240) : undefined
            }
            strokeLinecap="round"
          />
        ))}
      </svg>
    </div>
  );
}

export default ScrollFlowLines;
