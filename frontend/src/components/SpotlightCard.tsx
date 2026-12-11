'use client';

import { useEffect, useRef, type MouseEvent, type ReactNode } from 'react';

export interface SpotlightCardProps {
  children: ReactNode;
  className?: string;
}

/**
 * Interactive 3D-tilting Cream card wrapper driven smoothly via
 * requestAnimationFrame (no cursor-following white spotlight circle), paired
 * with soft shadow depth on hover.
 */
export function SpotlightCard({ children, className = '' }: SpotlightCardProps) {
  const cardRef = useRef<HTMLDivElement>(null);
  const rafRef = useRef<number | null>(null);
  const targetRef = useRef({ rx: 0, ry: 0, scale: 1 });
  const currentRef = useRef({ rx: 0, ry: 0, scale: 1 });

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
      const factor = 0.15;

      c.rx += (t.rx - c.rx) * factor;
      c.ry += (t.ry - c.ry) * factor;
      c.scale += (t.scale - c.scale) * factor;

      node.style.transform = `perspective(1000px) rotateX(${c.rx.toFixed(3)}deg) rotateY(${c.ry.toFixed(3)}deg) scale3d(${c.scale.toFixed(4)}, ${c.scale.toFixed(4)}, 1)`;

      const stillMoving =
        Math.abs(t.rx - c.rx) > 0.01 ||
        Math.abs(t.ry - c.ry) > 0.01 ||
        Math.abs(t.scale - c.scale) > 0.0005;

      if (stillMoving) {
        rafRef.current = window.requestAnimationFrame(tick);
      } else {
        c.rx = t.rx;
        c.ry = t.ry;
        c.scale = t.scale;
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
      rx: -ny * 4,
      ry: nx * 4,
      scale: 1.015,
    };
    startLoop();
  };

  const handleMouseEnter = () => {
    targetRef.current.scale = 1.015;
    startLoop();
  };

  const handleMouseLeave = () => {
    targetRef.current.rx = 0;
    targetRef.current.ry = 0;
    targetRef.current.scale = 1;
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
      <div className="relative z-10 h-full">{children}</div>
    </div>
  );
}

export default SpotlightCard;
