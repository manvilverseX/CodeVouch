'use client';

import { motion } from 'framer-motion';
import { useEffect, useRef, useState, type CSSProperties, type ReactNode } from 'react';

const GLYPHS = '0123456789ABCDEF#%&*+=/<>';

export function useReducedMotion() {
  const [r, setR] = useState(false);
  useEffect(() => {
    const q = window.matchMedia('(prefers-reduced-motion: reduce)');
    setR(q.matches);
    const on = () => setR(q.matches);
    q.addEventListener('change', on);
    return () => q.removeEventListener('change', on);
  }, []);
  return r;
}

/** Decodes text from noise into its final value, left to right. */
export function Scramble({
  text,
  duration = 900,
  delay = 0,
  className,
  style,
  glyphs = GLYPHS,
  play = true,
}: {
  text: string;
  duration?: number;
  delay?: number;
  className?: string;
  style?: CSSProperties;
  glyphs?: string;
  play?: boolean;
}) {
  const [out, setOut] = useState(() => (play ? text.replace(/\S/g, ' ') : text));
  const reduced = useReducedMotion();
  useEffect(() => {
    if (!play) return;
    if (reduced) {
      setOut(text);
      return;
    }
    let raf = 0;
    const start = performance.now() + delay;
    const tick = (now: number) => {
      const p = Math.min(1, Math.max(0, (now - start) / duration));
      const fixed = Math.floor(p * text.length);
      let s = '';
      for (let i = 0; i < text.length; i++) {
        const ch = text[i];
        if (i < fixed || ch === ' ') s += ch;
        else if (now < start) s += ' ';
        else s += glyphs[Math.floor(Math.random() * glyphs.length)];
      }
      setOut(s);
      if (p < 1) raf = requestAnimationFrame(tick);
    };
    raf = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(raf);
  }, [text, duration, delay, glyphs, reduced, play]);
  return (
    <span className={className} style={style} aria-label={text}>
      {out}
    </span>
  );
}

/** Masked line-by-line rise for giant headlines. */
export function RiseLines({ lines, delay = 0, className }: { lines: ReactNode[]; delay?: number; className?: string }) {
  return (
    <span className={className}>
      {lines.map((l, i) => (
        <span className="hero-line" key={i}>
          <motion.span
            style={{ display: 'inline-block' }}
            initial={{ y: '105%', rotateX: -70, opacity: 0 }}
            animate={{ y: '0%', rotateX: 0, opacity: 1 }}
            transition={{ duration: 1.1, delay: delay + i * 0.12, ease: [0.2, 0.9, 0.1, 1] }}
          >
            {l}
          </motion.span>
        </span>
      ))}
    </span>
  );
}

/** Animated counter that rolls up to `to`. */
export function Count({ to, decimals = 0, duration = 1400, suffix = '' }: { to: number; decimals?: number; duration?: number; suffix?: string }) {
  const [v, setV] = useState(0);
  useEffect(() => {
    let raf = 0;
    const s = performance.now();
    const tick = (n: number) => {
      const p = Math.min(1, (n - s) / duration);
      const e = 1 - Math.pow(1 - p, 4);
      setV(to * e);
      if (p < 1) raf = requestAnimationFrame(tick);
    };
    raf = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(raf);
  }, [to, duration]);
  return (
    <>
      {v.toFixed(decimals)}
      {suffix}
    </>
  );
}

/** One split-flap cell. Flips through glyphs before landing. */
function Flap({ ch, i, diff }: { ch: string; i: number; diff: boolean }) {
  const [shown, setShown] = useState(' ');
  const [flipKey, setFlipKey] = useState(0);
  const reduced = useReducedMotion();
  useEffect(() => {
    if (reduced) {
      setShown(ch);
      return;
    }
    const seq = '0123456789.,'.split('');
    let n = 0;
    const steps = 6 + i * 2;
    const id = setInterval(() => {
      n++;
      setFlipKey((k) => k + 1);
      if (n >= steps) {
        setShown(ch);
        clearInterval(id);
      } else setShown(seq[Math.floor(Math.random() * seq.length)]);
    }, 55);
    return () => clearInterval(id);
  }, [ch, i, reduced]);
  return (
    <span className={`flap ${diff ? 'diff' : ''}`}>
      <motion.span
        key={flipKey}
        initial={{ rotateX: -90 }}
        animate={{ rotateX: 0 }}
        transition={{ duration: 0.05 }}
      >
        {shown}
      </motion.span>
    </span>
  );
}

/** Split-flap number; characters differing from `compare` light up. */
export function SplitFlap({ value, compare }: { value: string; compare?: string }) {
  const pad = compare ? Math.max(value.length, compare.length) : value.length;
  const v = value.padStart(pad, ' ');
  const c = compare?.padStart(pad, ' ');
  return (
    <span className="flaps" aria-label={value}>
      {v.split('').map((ch, i) => (
        <Flap key={i + ch} ch={ch} i={i} diff={!!c && c[i] !== ch} />
      ))}
    </span>
  );
}

/** Tilts its child toward the pointer in 3D. */
export function Tilt({ children, max = 8, className, style }: { children: ReactNode; max?: number; className?: string; style?: CSSProperties }) {
  const ref = useRef<HTMLDivElement>(null);
  const reduced = useReducedMotion();
  return (
    <div
      ref={ref}
      className={className}
      style={{ ...style, transformStyle: 'preserve-3d', transition: 'transform .5s cubic-bezier(.2,.9,.1,1)' }}
      onPointerMove={(e) => {
        if (reduced || !ref.current) return;
        const r = ref.current.getBoundingClientRect();
        const x = (e.clientX - r.left) / r.width - 0.5;
        const y = (e.clientY - r.top) / r.height - 0.5;
        ref.current.style.transform = `perspective(900px) rotateY(${x * max}deg) rotateX(${-y * max}deg)`;
      }}
      onPointerLeave={() => {
        if (ref.current) ref.current.style.transform = '';
      }}
    >
      {children}
    </div>
  );
}

/** Crosshair cursor with live viewport coordinates (forensic measuring tool). */
export function Reticle() {
  const ref = useRef<HTMLDivElement>(null);
  const coords = useRef<HTMLSpanElement>(null);
  useEffect(() => {
    let x = -100,
      y = -100,
      cx = -100,
      cy = -100,
      raf = 0;
    const move = (e: PointerEvent) => {
      x = e.clientX;
      y = e.clientY;
      const hot = (e.target as HTMLElement)?.closest?.('button, a, [data-hot]');
      ref.current?.classList.toggle('hot', !!hot);
    };
    const loop = () => {
      cx += (x - cx) * 0.25;
      cy += (y - cy) * 0.25;
      if (ref.current) ref.current.style.transform = `translate3d(${cx}px, ${cy}px, 0)`;
      if (coords.current) coords.current.textContent = `X${String(Math.round(x)).padStart(4, '0')} Y${String(Math.round(y)).padStart(4, '0')}`;
      raf = requestAnimationFrame(loop);
    };
    window.addEventListener('pointermove', move);
    raf = requestAnimationFrame(loop);
    return () => {
      window.removeEventListener('pointermove', move);
      cancelAnimationFrame(raf);
    };
  }, []);
  return (
    <div className="reticle" ref={ref} aria-hidden>
      <div className="ring" />
      <span className="coords" ref={coords} />
    </div>
  );
}
