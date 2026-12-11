'use client';

import { useEffect, useRef } from 'react';

export interface ArchitecturalBackdropProps {
  /** Slightly stronger texture warmth on the Overview hero vs inner workspace views. */
  variant?: 'overview' | 'inner';
}

/**
 * Shared fluted architectural backdrop (`hero-ribbed-bg.jpg`) animated in two
 * gentle wave layers with subdued brightness and rich Bordo overlays so the
 * ribbed texture reads clearly without any harsh center glare.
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

  const primaryOpacity = variant === 'overview' ? 'opacity-55' : 'opacity-35';
  const secondaryOpacity = variant === 'overview' ? 'opacity-20' : 'opacity-10';

  return (
    <div
      aria-hidden="true"
      className="pointer-events-none fixed inset-0 z-0 overflow-hidden bg-[#3B080D]"
    >
      {/* Scroll parallax wrapper housing subdued flowing image wave layers */}
      <div
        ref={scrollLayerRef}
        className="absolute -inset-8"
        style={{ willChange: 'transform' }}
      >
        <div
          className={`cv-backdrop-wave-a absolute inset-0 bg-cover bg-center bg-no-repeat brightness-[0.68] contrast-[1.08] saturate-[1.15] ${primaryOpacity}`}
          style={{
            backgroundImage: "url('/images/hero-ribbed-bg.jpg')",
          }}
        />
        <div
          className={`cv-backdrop-wave-b absolute inset-0 bg-cover bg-center bg-no-repeat brightness-[0.65] contrast-[1.05] mix-blend-multiply ${secondaryOpacity}`}
          style={{
            backgroundImage: "url('/images/hero-ribbed-bg.jpg')",
          }}
        />
      </div>

      {/* Rich Bordo vertical tint calming bright center highlights cleanly */}
      <div
        className="absolute inset-0"
        style={{
          background:
            variant === 'overview'
              ? 'linear-gradient(180deg, rgba(44, 7, 11, 0.62) 0%, rgba(108, 21, 30, 0.56) 36%, rgba(74, 13, 20, 0.88) 74%, rgba(56, 8, 13, 0.97) 100%)'
              : 'linear-gradient(180deg, rgba(44, 7, 11, 0.78) 0%, rgba(74, 13, 20, 0.84) 45%, rgba(56, 8, 13, 0.96) 100%)',
        }}
      />

      {/* Balanced center-to-edge vignette so center text never sits on a bright hotspot */}
      <div
        className="absolute inset-0"
        style={{
          background:
            'radial-gradient(ellipse 90% 75% at 50% 35%, rgba(74, 13, 20, 0.48) 0%, rgba(30, 4, 7, 0.72) 100%)',
        }}
      />
    </div>
  );
}

export default ArchitecturalBackdrop;
