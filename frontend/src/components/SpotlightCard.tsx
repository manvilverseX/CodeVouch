'use client';

import { useState, type MouseEvent, type ReactNode } from 'react';

export interface SpotlightCardProps {
  children: ReactNode;
  className?: string;
  spotlightColor?: string;
}

/**
 * Interactive card wrapper providing cursor-tracking radial spotlight
 * illumination, subtle inner border glow, and smooth physical lift on hover.
 */
export function SpotlightCard({
  children,
  className = '',
  spotlightColor = 'rgba(255, 250, 242, 0.5)',
}: SpotlightCardProps) {
  const [coords, setCoords] = useState<{ x: number; y: number }>({ x: 0, y: 0 });
  const [isHovered, setIsHovered] = useState(false);

  const handleMouseMove = (event: MouseEvent<HTMLDivElement>) => {
    const rect = event.currentTarget.getBoundingClientRect();
    setCoords({
      x: event.clientX - rect.left,
      y: event.clientY - rect.top,
    });
  };

  return (
    <div
      onMouseMove={handleMouseMove}
      onMouseEnter={() => setIsHovered(true)}
      onMouseLeave={() => setIsHovered(false)}
      className={`group relative overflow-hidden rounded-2xl transition-all duration-300 ease-out hover:-translate-y-1.5 hover:shadow-[0_20px_40px_-15px_rgba(0,0,0,0.6)] ${className}`}
    >
      <div
        aria-hidden="true"
        className="pointer-events-none absolute inset-0 transition-opacity duration-300"
        style={{
          opacity: isHovered ? 1 : 0,
          background: `radial-gradient(420px circle at ${coords.x}px ${coords.y}px, ${spotlightColor}, transparent 65%)`,
        }}
      />
      <div
        aria-hidden="true"
        className="pointer-events-none absolute inset-0 rounded-2xl ring-1 ring-inset transition-all duration-300"
        style={{
          boxShadow: isHovered ? 'inset 0 0 0 1px rgba(86, 15, 22, 0.25)' : 'none',
        }}
      />
      <div className="relative z-10 h-full">{children}</div>
    </div>
  );
}

export default SpotlightCard;
