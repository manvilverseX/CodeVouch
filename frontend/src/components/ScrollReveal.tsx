'use client';

import { useEffect, useRef, useState, type ReactNode } from 'react';

export type ScrollRevealDirection = 'up' | 'left' | 'right';

export interface ScrollRevealProps {
  children: ReactNode;
  delayMs?: number;
  direction?: ScrollRevealDirection;
  className?: string;
}

const HIDDEN_STATE_BY_DIRECTION: Record<ScrollRevealDirection, string> = {
  up: 'translate-y-10 translate-x-0 scale-[0.97] opacity-0',
  left: '-translate-x-8 translate-y-6 scale-[0.97] opacity-0',
  right: 'translate-x-8 translate-y-6 scale-[0.97] opacity-0',
};

/**
 * Synchronized IntersectionObserver reveal gliding elements cleanly from
 * directional offsets (`up`, `left`, `right`) into resting position using
 * the unified `cubic-bezier(0.22, 1, 0.36, 1)` motion curve.
 */
export function ScrollReveal({
  children,
  delayMs = 0,
  direction = 'up',
  className = '',
}: ScrollRevealProps) {
  const containerRef = useRef<HTMLDivElement>(null);
  const [isVisible, setIsVisible] = useState(false);

  useEffect(() => {
    const node = containerRef.current;
    if (!node || typeof IntersectionObserver === 'undefined') {
      setIsVisible(true);
      return;
    }

    const observer = new IntersectionObserver(
      (entries) => {
        for (const entry of entries) {
          if (entry.isIntersecting) {
            setIsVisible(true);
            observer.unobserve(entry.target);
          }
        }
      },
      {
        threshold: 0.08,
        rootMargin: '0px 0px -16px 0px',
      },
    );

    observer.observe(node);
    return () => observer.disconnect();
  }, []);

  return (
    <div
      ref={containerRef}
      style={{
        transitionDelay: `${delayMs}ms`,
        transitionTimingFunction: 'cubic-bezier(0.22, 1, 0.36, 1)',
      }}
      className={`transition-all duration-700 ${
        isVisible
          ? 'translate-x-0 translate-y-0 scale-100 opacity-100'
          : HIDDEN_STATE_BY_DIRECTION[direction]
      } ${className}`}
    >
      {children}
    </div>
  );
}

export default ScrollReveal;
