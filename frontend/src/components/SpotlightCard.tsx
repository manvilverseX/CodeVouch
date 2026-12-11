'use client';

import { useState, type MouseEvent, type ReactNode } from 'react';

export interface SpotlightCardProps {
  children: ReactNode;
  className?: string;
}

/**
 * Interactive 3D-tilting Cream card wrapper synchronized with the global
 * `cubic-bezier(0.22, 1, 0.36, 1)` motion curve, tracking normalized pointer
 * coordinates (-1..1) with luminous Cream border and inner Bordo sheen.
 */
export function SpotlightCard({ children, className = '' }: SpotlightCardProps) {
  const [cursor, setCursor] = useState<{
    x: number;
    y: number;
    nx: number;
    ny: number;
  }>({ x: 0, y: 0, nx: 0, ny: 0 });
  const [isHovered, setIsHovered] = useState(false);

  const handleMouseMove = (event: MouseEvent<HTMLDivElement>) => {
    const rect = event.currentTarget.getBoundingClientRect();
    const x = event.clientX - rect.left;
    const y = event.clientY - rect.top;
    const nx = rect.width > 0 ? (x / rect.width) * 2 - 1 : 0;
    const ny = rect.height > 0 ? (y / rect.height) * 2 - 1 : 0;
    setCursor({ x, y, nx, ny });
  };

  const handleMouseLeave = () => {
    setIsHovered(false);
    setCursor((prev) => ({ ...prev, nx: 0, ny: 0 }));
  };

  const rotateX = isHovered ? (-cursor.ny * 4.5).toFixed(2) : '0';
  const rotateY = isHovered ? (cursor.nx * 4.5).toFixed(2) : '0';
  const tiltTransform = isHovered
    ? `perspective(1000px) rotateX(${rotateX}deg) rotateY(${rotateY}deg) scale3d(1.015, 1.015, 1.015)`
    : 'perspective(1000px) rotateX(0deg) rotateY(0deg) scale3d(1, 1, 1)';

  return (
    <div
      onMouseMove={handleMouseMove}
      onMouseEnter={() => setIsHovered(true)}
      onMouseLeave={handleMouseLeave}
      style={{
        transform: tiltTransform,
        transitionTimingFunction: 'cubic-bezier(0.22, 1, 0.36, 1)',
      }}
      className={`group relative overflow-hidden rounded-2xl transition-all duration-300 hover:shadow-[0_24px_48px_-16px_rgba(0,0,0,0.65)] ${className}`}
    >
      {/* Inner Bordo sheen contrasting cleanly on the Cream surface */}
      <div
        aria-hidden="true"
        className="pointer-events-none absolute inset-0 transition-opacity duration-300"
        style={{
          opacity: isHovered ? 1 : 0,
          background: `radial-gradient(420px circle at ${cursor.x}px ${cursor.y}px, rgba(108, 21, 30, 0.12), transparent 65%)`,
        }}
      />

      {/* Luminous Cream border highlight */}
      <div
        aria-hidden="true"
        className="pointer-events-none absolute inset-0 rounded-2xl p-[1.5px] transition-opacity duration-300"
        style={{
          opacity: isHovered ? 1 : 0,
          background: `radial-gradient(320px circle at ${cursor.x}px ${cursor.y}px, rgba(245, 218, 191, 0.28), transparent 65%)`,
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
