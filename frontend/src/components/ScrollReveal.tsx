'use client';

import { useEffect, useRef, useState, type ReactNode } from 'react';

export interface ScrollRevealProps {
  children: ReactNode;
  delayMs?: number;
  className?: string;
}

/**
 * Bold IntersectionObserver scroll reveal gliding cards from recessed scale/offset
 * into crisp full visibility over 700ms cubic-bezier(0.16, 1, 0.3, 1).
 */
export function ScrollReveal({
  children,
  delayMs = 0,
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
        threshold: 0.1,
        rootMargin: '0px 0px -20px 0px',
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
        transitionTimingFunction: 'cubic-bezier(0.16, 1, 0.3, 1)',
      }}
      className={`transition-all duration-700 ${
        isVisible
          ? 'translate-y-0 scale-100 opacity-100'
          : 'translate-y-12 scale-[0.97] opacity-0'
      } ${className}`}
    >
      {children}
    </div>
  );
}

export default ScrollReveal;
