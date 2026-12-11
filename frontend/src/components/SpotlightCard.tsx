'use client';

import { useEffect, useRef, type MouseEvent, type ReactNode } from 'react';

export interface SpotlightCardProps {
  children: ReactNode;
  className?: string;
}

/**
 * High-framerate 3D-tilting Cream card wrapper driven via requestAnimationFrame
 * and direct CSS custom properties (--sx, --sy, --so) for zero React re-renders
 * during pointer movement.
 */
export function SpotlightCard({ children, className = '' }: SpotlightCardProps) {
  const cardRef = useRef<HTMLDivElement>(null);
  const rafRef = useRef<number | null>(null);
  const targetRef = useRef({ rx: 0, ry: 0, scale: 1, x: 0, y: 0, opacity: 0 });
  const currentRef = useRef({ rx: 0, ry: 0, scale: 1, x: 0, y: 0, opacity: 0 });

  useEffect(() => {
    return () => {
      if (rafRef.current !== null) {
        window.cancelAnimationFrame(rafRef.current);
      }
    };
  }, []);

  const startLoop = () => {
    if (rafRef.current !== null) {
      return;
    }

    const tick = () => {
      const node = cardRef.current;
      if (!node) {
        rafRef.current = null;
        return;
      }

      const t = targetRef.current;
      const c = currentRef.current;
      const factor = 0.16;

      c.rx += (t.rx - c.rx) * factor;
      c.ry += (t.ry - c.ry) * factor;
      c.scale += (t.scale - c.scale) * factor;
      c.x += (t.x - c.x) * 0.25;
      c.y += (t.y - c.y) * 0.25;
      c.opacity += (t.opacity - c.opacity) * 0.18;

      node.style.transform = `perspective(1000px) rotateX(${c.rx.toFixed(3)}deg) rotateY(${c.ry.toFixed(3)}deg) scale3d(${c.scale.toFixed(4)}, ${c.scale.toFixed(4)}, 1)`;
      node.style.setProperty('--sx', `${c.x.toFixed(1)}px`);
      node.style.setProperty('--sy', `${c.y.toFixed(1)}px`);
      node.style.setProperty('--so', c.opacity.toFixed(3));

      const stillMoving =
        Math.abs(t.rx - c.rx) > 0.01 ||
        Math.abs(t.ry - c.ry) > 0.01 ||
        Math.abs(t.scale - c.scale) > 0.0005 ||
        Math.abs(t.opacity - c.opacity) > 0.005;

      if (stillMoving) {
        rafRef.current = window.requestAnimationFrame(tick);
      } else {
        c.rx = t.rx;
        c.ry = t.ry;
        c.scale = t.scale;
        c.opacity = t.opacity;
        rafRef.current = null;
      }
    };

    rafRef.current = window.requestAnimationFrame(tick);
  };

  const handleMouseMove = (event: MouseEvent<HTMLDivElement>) => {
    const rect = event.currentTarget.getBoundingClientRect();
    const x = event.clientX - rect.left;
    const y = event.clientY - rect.top;
    const nx = rect.width > 0 ? (x / rect.width) * 2 - 1 : 0;
    const ny = rect.height > 0 ? (y / rect.height) * 2 - 1 : 0;

    targetRef.current = {
      rx: -ny * 4.5,
      ry: nx * 4.5,
      scale: 1.015,
      x,
      y,
      opacity: 1,
    };
    startLoop();
  };

  const handleMouseEnter = () => {
    targetRef.current.opacity = 1;
    targetRef.current.scale = 1.015;
    startLoop();
  };

  const handleMouseLeave = () => {
    targetRef.current.rx = 0;
    targetRef.current.ry = 0;
    targetRef.current.scale = 1;
    targetRef.current.opacity = 0;
    startLoop();
  };

  return (
    <div
      ref={cardRef}
      onMouseMove={handleMouseMove}
      onMouseEnter={handleMouseEnter}
      onMouseLeave={handleMouseLeave}
      style={{ willChange: 'transform' }}
      className={`group relative overflow-hidden rounded-2xl transition-shadow duration-300 hover:shadow-[0_24px_48px_-16px_rgba(0,0,0,0.65)] ${className}`}
    >
      {/* Inner Bordo sheen contrasting cleanly on the Cream surface */}
      <div
        aria-hidden="true"
        className="pointer-events-none absolute inset-0"
        style={{
          opacity: 'var(--so, 0)',
          background:
            'radial-gradient(420px circle at var(--sx, 50%) var(--sy, 50%), rgba(108, 21, 30, 0.12), transparent 65%)',
        }}
      />

      {/* Luminous Cream border highlight */}
      <div
        aria-hidden="true"
        className="pointer-events-none absolute inset-0 rounded-2xl p-[1.5px]"
        style={{
          opacity: 'var(--so, 0)',
          background:
            'radial-gradient(320px circle at var(--sx, 50%) var(--sy, 50%), rgba(245, 218, 191, 0.28), transparent 65%)',
          WebkitMask:
            'linear-gradient(#fff 0 0) content-box, linear-gradient(#fff 0 0)',
          WebkitMaskComposite: 'xor',
          maskComposite: 'exclude',
        }}
      />

      <div className="relative z-10 h-full">{children}</div>
    </div>
  );
}

export default SpotlightCard;
