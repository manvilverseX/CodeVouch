'use client';

import { AnimatePresence, motion } from 'framer-motion';
import { useEffect, useRef, useState, type ReactNode } from 'react';

/** Longer than leaving and entering together at normal speed. */
const FAILSAFE_MS = 1900;

/** Blur-and-wipe between screens. */
export default function ViewTransition({ viewKey, children }: { viewKey: string; children: ReactNode }) {
  // Frames can stall on a busy machine. Navigation must not wait for them to resume: show a
  // screen that is stuck hidden, and drop an old one that is stuck leaving.
  const [overdueKey, setOverdueKey] = useState<string | null>(null);
  const [generation, setGeneration] = useState(0);
  const latestKey = useRef(viewKey);
  latestKey.current = viewKey;
  const shownKey = useRef(viewKey);

  useEffect(() => {
    setOverdueKey(null);
    const timer = window.setTimeout(() => {
      setOverdueKey(viewKey);
      if (shownKey.current !== viewKey) {
        shownKey.current = viewKey;
        setGeneration((g) => g + 1);
      }
    }, FAILSAFE_MS);
    return () => window.clearTimeout(timer);
  }, [viewKey]);

  return (
    <div className={overdueKey === viewKey ? 'view-shown' : undefined}>
      <AnimatePresence
        key={generation}
        mode="wait"
        onExitComplete={() => {
          shownKey.current = latestKey.current;
        }}
      >
        <motion.div
          key={viewKey}
          initial={{ opacity: 0, filter: 'blur(14px)', clipPath: 'inset(0 0 100% 0)' }}
          animate={{
            opacity: 1,
            filter: 'blur(0px)',
            clipPath: 'inset(0 0 0% 0)',
            // Cleared afterwards: a leftover filter would pin dialogs to the page, not the window.
            transitionEnd: { filter: 'none', clipPath: 'none' },
          }}
          exit={{
            opacity: 0,
            filter: ['blur(0px)', 'blur(10px)'],
            clipPath: ['inset(0% 0 0 0)', 'inset(100% 0 0 0)'],
          }}
          transition={{ duration: 0.7, ease: [0.7, 0, 0.2, 1] }}
        >
          {children}
        </motion.div>
      </AnimatePresence>
    </div>
  );
}
