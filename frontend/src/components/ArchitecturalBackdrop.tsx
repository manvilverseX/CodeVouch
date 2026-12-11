'use client';

import { useEffect, useRef } from 'react';

export interface ArchitecturalBackdropProps {
  /** Slightly stronger texture warmth on the Overview hero vs inner workspace views. */
  variant?: 'overview' | 'inner';
}

/**
 * Shared fluted architectural glass/copper backdrop (`hero-ribbed-bg.jpg`) tinted
 * seamlessly with Bordo (`#4A0D14` / `#6C151E`) gradients and Obsidian edge
 * vignettes, tracking vertical scroll via pure GPU `translate3d` parallax.
 */
export function ArchitecturalBackdrop({ variant = 'overview' }: ArchitecturalBackdropProps) {
  const textureRef = useRef<HTMLDivElement>(null);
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
      if (textureRef.current) {
        const py = Math.min(0, -(yVal * 0.08));
        textureRef.current.style.transform = `translate3d(0, ${py.toFixed(2)}px, 0) scale(1.06)`;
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

  const imageOpacity = variant === 'overview' ? 'opacity-90' : 'opacity-55';

  return (
    <div
      aria-hidden="true"
      className="pointer-events-none fixed inset-0 z-0 overflow-hidden bg-[#3B080D]"
    >
      {/* Fluted architectural glass/copper photograph */}
      <div
        ref={textureRef}
        className={`absolute -inset-x-6 -top-6 h-[115vh] bg-cover bg-center bg-no-repeat transition-opacity duration-500 ${imageOpacity}`}
        style={{
          backgroundImage: "url('/images/hero-ribbed-bg.jpg')",
          transform: 'translate3d(0, 0, 0) scale(1.06)',
          willChange: 'transform',
        }}
      />

      {/* Deep Bordo radial + vertical tint harmonizing silver/copper ribs with #6C151E and #4A0D14 */}
      <div
        className="absolute inset-0"
        style={{
          background:
            variant === 'overview'
              ? 'linear-gradient(180deg, rgba(42, 6, 10, 0.56) 0%, rgba(108, 21, 30, 0.42) 34%, rgba(74, 13, 20, 0.86) 72%, rgba(56, 8, 13, 0.98) 100%)'
              : 'linear-gradient(180deg, rgba(42, 6, 10, 0.72) 0%, rgba(74, 13, 20, 0.78) 45%, rgba(56, 8, 13, 0.94) 100%)',
        }}
      />

      {/* Side & center vignette for sharp typography legibility */}
      <div
        className="absolute inset-0"
        style={{
          background:
            'radial-gradient(ellipse 90% 75% at 50% 35%, rgba(74, 13, 20, 0.18) 0%, rgba(30, 4, 7, 0.62) 100%)',
        }}
      />
    </div>
  );
}

export default ArchitecturalBackdrop;
