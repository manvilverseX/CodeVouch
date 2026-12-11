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
  up: 'translate3d(0, 24px, 0)',
  left: 'translate3d(-20px, 14px, 0)',
  right: 'translate3d(20px, 14px, 0)',
};

/**
 * Pure GPU-composited (`transform`, `opacity`) IntersectionObserver reveal
 * gliding elements smoothly into place with zero layout reflow.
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
        rootMargin: '0px 0px -12px 0px',
      },
    );

    observer.observe(node);
    return () => observer.disconnect();
  }, []);

  return (
    <div
      ref={containerRef}
      style={{
        opacity: isVisible ? 1 : 0,
        transform: isVisible ? 'translate3d(0, 0, 0)' : HIDDEN_STATE_BY_DIRECTION[direction],
        transitionProperty: 'transform, opacity',
        transitionDuration: '760ms',
        transitionTimingFunction: 'cubic-bezier(0.22, 1, 0.36, 1)',
        transitionDelay: `${delayMs}ms`,
        willChange: isVisible ? 'auto' : 'transform, opacity',
      }}
      className={className}
    >
      {children}
    </div>
  );
}

export default ScrollReveal;
