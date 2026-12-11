'use client';

import { useEffect, useRef, useState } from 'react';

interface ParallaxRibbon {
  id: string;
  speedY: number;
  speedX: number;
  opacity: number;
  width: number;
  d: string;
  dashed?: string;
}

/**
 * Wide, gentle architectural arcs whose shapes stay naturally calm while
 * gliding smoothly via GPU parallax as the user scrolls.
 */
const PARALLAX_RIBBONS: ParallaxRibbon[] = [
  {
    id: 'ribbon-primary',
    speedY: -0.09,
    speedX: 0.02,
    opacity: 0.11,
    width: 1.25,
    d: 'M -160 210 C 260 90, 620 420, 1080 260 C 1320 180, 1500 220, 1660 310',
  },
  {
    id: 'ribbon-secondary',
    speedY: -0.055,
    speedX: -0.015,
    opacity: 0.075,
    width: 1.0,
    d: 'M -180 340 C 240 490, 740 180, 1180 390 C 1380 480, 1520 420, 1680 360',
  },
  {
    id: 'ribbon-tracer',
    speedY: -0.13,
    speedX: 0.012,
    opacity: 0.09,
    width: 1.0,
    dashed: '4 10',
    d: 'M -140 540 C 310 380, 690 680, 1140 500 C 1360 410, 1510 510, 1660 610',
  },
  {
    id: 'ribbon-deep',
    speedY: -0.07,
    speedX: -0.01,
    opacity: 0.08,
    width: 1.15,
    d: 'M -160 760 C 340 620, 760 880, 1220 710 C 1410 640, 1540 720, 1680 790',
  },
];

/**
 * Natural scroll-reactive background contours that dissolve softly into the
 * Bordo canvas and glide via damped parallax without jarring squirming.
 */
export function ScrollFlowLines() {
  const [scrollOffset, setScrollOffset] = useState(0);
  const targetRef = useRef(0);
  const currentRef = useRef(0);
  const rafRef = useRef<number | null>(null);

  useEffect(() => {
    if (typeof window === 'undefined') {
      return;
    }

    const reducedMotion = window.matchMedia?.('(prefers-reduced-motion: reduce)').matches;
    targetRef.current = window.scrollY;
    currentRef.current = window.scrollY;
    setScrollOffset(window.scrollY);

    if (reducedMotion) {
      return;
    }

    const step = () => {
      const delta = targetRef.current - currentRef.current;
      if (Math.abs(delta) > 0.2) {
        currentRef.current += delta * 0.09;
        setScrollOffset(currentRef.current);
        rafRef.current = window.requestAnimationFrame(step);
      } else {
        currentRef.current = targetRef.current;
        setScrollOffset(currentRef.current);
        rafRef.current = null;
      }
    };

    const onScroll = () => {
      targetRef.current = window.scrollY;
      if (rafRef.current === null) {
        rafRef.current = window.requestAnimationFrame(step);
      }
    };

    window.addEventListener('scroll', onScroll, { passive: true });
    return () => {
      window.removeEventListener('scroll', onScroll);
      if (rafRef.current !== null) {
        window.cancelAnimationFrame(rafRef.current);
      }
    };
  }, []);

  return (
    <div
      aria-hidden="true"
      className="pointer-events-none fixed inset-0 z-[1] overflow-hidden"
      style={{
        maskImage:
          'radial-gradient(ellipse 88% 82% at 50% 48%, rgba(0,0,0,1) 30%, rgba(0,0,0,0) 100%)',
        WebkitMaskImage:
          'radial-gradient(ellipse 88% 82% at 50% 48%, rgba(0,0,0,1) 30%, rgba(0,0,0,0) 100%)',
      }}
    >
      <svg
        className="h-full w-full"
        preserveAspectRatio="xMidYMid slice"
        viewBox="0 0 1440 900"
      >
        <defs>
          <linearGradient id="cv-flow-fade" x1="0%" y1="0%" x2="100%" y2="0%">
            <stop offset="0%" stopColor="#F5DABF" stopOpacity="0" />
            <stop offset="22%" stopColor="#F5DABF" stopOpacity="1" />
            <stop offset="78%" stopColor="#F5DABF" stopOpacity="1" />
            <stop offset="100%" stopColor="#F5DABF" stopOpacity="0" />
          </linearGradient>
        </defs>

        {PARALLAX_RIBBONS.map((ribbon) => {
          const translateY = ((scrollOffset * ribbon.speedY) % 180).toFixed(2);
          const translateX = (Math.sin(scrollOffset * 0.0018) * 18 * Math.sign(ribbon.speedX)).toFixed(2);
          return (
            <g
              key={ribbon.id}
              style={{
                transform: `translate3d(${translateX}px, ${translateY}px, 0)`,
              }}
            >
              <path
                d={ribbon.d}
                fill="none"
                stroke="url(#cv-flow-fade)"
                strokeOpacity={ribbon.opacity}
                strokeWidth={ribbon.width}
                strokeDasharray={ribbon.dashed}
                strokeDashoffset={
                  ribbon.dashed ? -((scrollOffset * 0.14) % 280) : undefined
                }
                strokeLinecap="round"
              />
            </g>
          );
        })}
      </svg>
    </div>
  );
}

export default ScrollFlowLines;
