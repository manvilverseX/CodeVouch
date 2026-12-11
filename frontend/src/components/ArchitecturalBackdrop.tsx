'use client';

import { useEffect, useRef } from 'react';

export interface ArchitecturalBackdropProps {
  /** Slightly stronger texture warmth on the Overview hero vs inner workspace views. */
  variant?: 'overview' | 'inner';
}

/**
 * Shared fluted architectural glass/copper backdrop (`hero-ribbed-bg.jpg`) animated
 * in two slow counter-drifting GPU wave layers (`cv-backdrop-wave-a` & `-b`)
 * paired with gentle vertical scroll parallax and deep Bordo vignettes.
 */
export function ArchitecturalBackdrop({ variant = 'overview' }: ArchitecturalBackdropProps) {
  const scrollLayerRef = useRef<HTMLDivElement>(null);
  const rafRef = useRef<number | null>(null);

  useEffect(() => {
    if (typeof window === 'undefined') {
      return;
    }

    const reducedMotion = window.matchMedia?.('(prefers-reduced-motion: reduce)').matches;
    if (reducedMotion) {
      return;
    }

    let currentY = window.scrollY;
    let targetY = window.scrollY;

    const applyShift = (yVal: number) => {
      if (scrollLayerRef.current) {
        const py = Math.min(0, -(yVal * 0.08));
        scrollLayerRef.current.style.transform = `translate3d(0, ${py.toFixed(2)}px, 0)`;
      }
    };

    applyShift(currentY);

    const step = () => {
      const diff = targetY - currentY;
      if (Math.abs(diff) > 0.25) {
        currentY += diff * 0.12;
        applyShift(currentY);
        rafRef.current = window.requestAnimationFrame(step);
      } else {
        currentY = targetY;
        applyShift(currentY);
        rafRef.current = null;
      }
    };

    const onScroll = () => {
      targetY = window.scrollY;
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

  const primaryOpacity = variant === 'overview' ? 'opacity-85' : 'opacity-50';
  const secondaryOpacity = variant === 'overview' ? 'opacity-35' : 'opacity-20';

  return (
    <div
      aria-hidden="true"
      className="pointer-events-none fixed inset-0 z-0 overflow-hidden bg-[#3B080D]"
    >
      {/* Scroll parallax wrapper housing two out-of-phase flowing image wave layers */}
      <div
        ref={scrollLayerRef}
        className="absolute -inset-8"
        style={{ willChange: 'transform' }}
      >
        <div
          className={`cv-backdrop-wave-a absolute inset-0 bg-cover bg-center bg-no-repeat ${primaryOpacity}`}
          style={{
            backgroundImage: "url('/images/hero-ribbed-bg.jpg')",
          }}
        />
        <div
          className={`cv-backdrop-wave-b absolute inset-0 bg-cover bg-center bg-no-repeat mix-blend-soft-light ${secondaryOpacity}`}
          style={{
            backgroundImage: "url('/images/hero-ribbed-bg.jpg')",
          }}
        />
      </div>

      {/* Deep Bordo radial + vertical tint harmonizing silver/copper waves with #6C151E and #4A0D14 */}
      <div
        className="absolute inset-0"
        style={{
          background:
            variant === 'overview'
              ? 'linear-gradient(180deg, rgba(42, 6, 10, 0.52) 0%, rgba(108, 21, 30, 0.38) 36%, rgba(74, 13, 20, 0.84) 74%, rgba(56, 8, 13, 0.96) 100%)'
              : 'linear-gradient(180deg, rgba(42, 6, 10, 0.72) 0%, rgba(74, 13, 20, 0.78) 45%, rgba(56, 8, 13, 0.94) 100%)',
        }}
      />

      {/* Side & center vignette for sharp typography legibility */}
      <div
        className="absolute inset-0"
        style={{
          background:
            'radial-gradient(ellipse 90% 75% at 50% 35%, rgba(74, 13, 20, 0.16) 0%, rgba(30, 4, 7, 0.6) 100%)',
        }}
      />
    </div>
  );
}

export default ArchitecturalBackdrop;
