'use client';

import { AnimatePresence, motion, useReducedMotion } from 'framer-motion';
import { useEffect, useRef, useState, type ReactNode } from 'react';

/** Longer than both animations together at normal speed. */
const FAILSAFE_MS = 1200;

export interface ViewTransitionProps {
  viewKey: string;
  /** The old view has gone and the new one is about to mount. */
  onSwap: () => void;
  /** The new view is in place and fully drawn. */
  onSettled: () => void;
  children: ReactNode;
}

/** Blur-and-wipe between views. */
export function ViewTransition({ viewKey, onSwap, onSettled, children }: ViewTransitionProps) {
  const reduced = useReducedMotion();

  // Frames can stall on a busy machine. Navigation must not wait for them to resume: show a
  // view that is stuck hidden, and drop an old view that is stuck leaving.
  const [overdueKey, setOverdueKey] = useState<string | null>(null);
  const [generation, setGeneration] = useState(0);
  const latestKeyRef = useRef(viewKey);
  latestKeyRef.current = viewKey;
  const shownKeyRef = useRef(viewKey);

  useEffect(() => {
    setOverdueKey(null);
    const timer = window.setTimeout(() => {
      setOverdueKey(viewKey);
      if (shownKeyRef.current !== viewKey) {
        shownKeyRef.current = viewKey;
        setGeneration((prev) => prev + 1);
      }
    }, FAILSAFE_MS);
    return () => window.clearTimeout(timer);
  }, [viewKey]);

  // Runs after the forced view is in the page, so a pending scroll has its target.
  useEffect(() => {
    if (generation > 0) {
      onSwap();
      onSettled();
    }
  }, [generation, onSwap, onSettled]);

  const handleExitComplete = () => {
    shownKeyRef.current = latestKeyRef.current;
    onSwap();
  };

  return (
    <div className={overdueKey === viewKey ? 'cv-view-shown' : undefined}>
      <AnimatePresence
        key={generation}
        mode="wait"
        initial={false}
        onExitComplete={handleExitComplete}
      >
        <motion.div
          key={viewKey}
          initial={{ opacity: 0, filter: 'blur(14px)', clipPath: 'inset(0% 0% 100% 0%)' }}
          animate={{
            opacity: 1,
            filter: 'blur(0px)',
            clipPath: 'inset(0% 0% 0% 0%)',
            // Cleared afterwards so focus outlines and corner marks are not cut off.
            transitionEnd: { filter: 'none', clipPath: 'none' },
          }}
          exit={{
            opacity: 0,
            filter: ['blur(0px)', 'blur(10px)'],
            clipPath: ['inset(0% 0% 0% 0%)', 'inset(100% 0% 0% 0%)'],
            transition: { duration: reduced ? 0 : 0.3, ease: [0.7, 0, 0.2, 1] },
          }}
          transition={{ duration: reduced ? 0 : 0.55, ease: [0.7, 0, 0.2, 1] }}
          onAnimationComplete={onSettled}
        >
          {children}
        </motion.div>
      </AnimatePresence>
    </div>
  );
}

export default ViewTransition;
