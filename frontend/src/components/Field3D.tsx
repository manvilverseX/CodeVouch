'use client';

import { Canvas, useFrame, useThree } from '@react-three/fiber';
import { useEffect, useMemo, useRef } from 'react';
import * as THREE from 'three';
import { EVAL_SNAPSHOT } from '@/data/eval-snapshot';

/**
 * The background: ~3,000 punch-card holes (80 columns × 12 rows × 3 cards).
 * Each view re-arranges the same holes into a new formation, so the
 * evidence "material" visibly travels with the case through the app.
 *   cards  → stacked IBM 80-column cards (legacy at rest)
 *   helix  → a double helix (the evidence chain being built)
 *   split  → two facing planes (COBOL left, Java right)
 *   deck   → a loose orbit (cards awaiting review)
 *   towers → three columns (baseline arms)
 *   ring   → linked rings (the hash-chained ledger)
 */
export type Formation = 'cards' | 'helix' | 'split' | 'deck' | 'towers' | 'ring';

const COLS = 80;
const ROWS = 12;
const CARDS = 3;
const N = COLS * ROWS * CARDS;
const SODIUM = new THREE.Color('#ff8a2a');
/** Recorded INTCALC held-out parity per arm, so the background agrees with the Baseline screen. */
const ARM_HEIGHTS = (['B0', 'B1', 'B2'] as const).map((arm) => {
  const r = EVAL_SNAPSHOT.baselineRuns.find((x) => x.arm === arm && x.module === 'INTCALC');
  return r ? Number(r.heldoutMatched.median) / r.heldoutTotal : 0;
});

function rand(i: number) {
  const x = Math.sin(i * 12.9898 + 78.233) * 43758.5453;
  return x - Math.floor(x);
}

function layout(f: Formation): Float32Array {
  const p = new Float32Array(N * 3);
  for (let i = 0; i < N; i++) {
    const card = Math.floor(i / (COLS * ROWS));
    const k = i % (COLS * ROWS);
    const col = k % COLS;
    const row = Math.floor(k / COLS);
    let x = 0,
      y = 0,
      z = 0;
    switch (f) {
      case 'cards': {
        x = (col - COLS / 2) * 0.16 + card * 0.9 + 4.2;
        y = (ROWS / 2 - row) * 0.34 - card * 0.55 + 0.6;
        z = -card * 2.2 - 3;
        break;
      }
      case 'helix': {
        const t = (i / N) * Math.PI * 14;
        const strand = i % 2 === 0 ? 0 : Math.PI;
        const r = 2.1 + (rand(i) - 0.5) * 0.25;
        x = (i / N - 0.5) * 30;
        y = Math.cos(t + strand) * r;
        z = Math.sin(t + strand) * r - 3;
        break;
      }
      case 'split': {
        const side = card === 0 ? -1 : card === 1 ? 1 : (col % 2 === 0 ? -1 : 1);
        const cc = card === 2 ? Math.floor(col / 2) : col;
        x = side * (7 + (cc % 40) * 0.13);
        y = (ROWS / 2 - row) * 0.42 + (cc >= 40 ? -5.4 : 0) + 2.6;
        z = -3 - (cc % 40) * 0.06 * (side > 0 ? 1 : 1) - (card === 2 ? 1.4 : 0);
        break;
      }
      case 'deck': {
        const a = rand(i) * Math.PI * 2;
        const b = Math.acos(2 * rand(i + 999) - 1);
        const r = 5 + rand(i + 77) * 4;
        x = r * Math.sin(b) * Math.cos(a) + 6;
        y = r * Math.cos(b) * 0.6;
        z = r * Math.sin(b) * Math.sin(a) - 8;
        break;
      }
      case 'towers': {
        const arm = i % 3;
        const h = ARM_HEIGHTS[arm];
        const idx = Math.floor(i / 3);
        const per = Math.floor(N / 3);
        const layer = Math.floor(idx / 16);
        const layers = per / 16;
        const a = (idx % 16) / 16 * Math.PI * 2;
        x = (arm - 1) * 5 + Math.cos(a) * 1.1;
        z = Math.sin(a) * 1.1 - 10;
        y = -5 + (layer / layers) * 10 * h;
        break;
      }
      case 'ring': {
        const link = i % 8;
        const t = rand(i) * Math.PI * 2;
        const R = 1.5;
        const tube = 0.25 * Math.sqrt(rand(i + 5));
        const tt = rand(i + 9) * Math.PI * 2;
        const rr = R + tube * Math.cos(tt);
        const lx = rr * Math.cos(t);
        const ly = rr * Math.sin(t);
        const lz = tube * Math.sin(tt);
        const even = link % 2 === 0;
        x = (link - 3.5) * 2.4 + lx;
        y = even ? ly : lz;
        z = (even ? lz : ly) - 9;
        break;
      }
    }
    p[i * 3] = x;
    p[i * 3 + 1] = y;
    p[i * 3 + 2] = z;
  }
  return p;
}

const PALETTE: Record<Formation, [string, string]> = {
  cards: ['#8cffa8', '#3a3f46'],
  helix: ['#8cffa8', '#6f8bff'],
  split: ['#8cffa8', '#6f8bff'],
  deck: ['#ece6d8', '#2c3138'],
  towers: ['#8cffa8', '#3a3f46'],
  ring: ['#8cffa8', '#ece6d8'],
};

function Holes({ formation, accent }: { formation: Formation; accent: number }) {
  const mesh = useRef<THREE.InstancedMesh>(null);
  const targets = useMemo(() => {
    const all = {} as Record<Formation, Float32Array>;
    (['cards', 'helix', 'split', 'deck', 'towers', 'ring'] as Formation[]).forEach((f) => (all[f] = layout(f)));
    return all;
  }, []);
  const current = useMemo(() => new Float32Array(targets.cards), [targets]);
  const punched = useMemo(() => Array.from({ length: N }, (_, i) => rand(i * 3.1) < 0.14), []);
  const dummy = useMemo(() => new THREE.Object3D(), []);
  const colorA = useMemo(() => new THREE.Color(), []);
  const colorB = useMemo(() => new THREE.Color(), []);
  const tmp = useMemo(() => new THREE.Color(), []);
  const switchedAt = useRef(0);
  const prevFormation = useRef<Formation>(formation);
  const { pointer, clock } = useThree();

  useEffect(() => {
    if (prevFormation.current !== formation) {
      switchedAt.current = clock.getElapsedTime();
      prevFormation.current = formation;
    }
  }, [formation, clock]);

  useFrame((state) => {
    const m = mesh.current;
    if (!m) return;
    const t = state.clock.getElapsedTime();
    const since = t - switchedAt.current;
    const target = targets[formation];
    const [a, b] = PALETTE[formation];
    colorA.set(a);
    colorB.set(b);
    for (let i = 0; i < N; i++) {
      // staggered wave: holes start moving at different times after a switch
      const delay = (i % COLS) / COLS * 0.9 + rand(i) * 0.4;
      const k = since > delay ? 0.06 : 0.004;
      const ix = i * 3;
      current[ix] += (target[ix] - current[ix]) * k;
      current[ix + 1] += (target[ix + 1] - current[ix + 1]) * k;
      current[ix + 2] += (target[ix + 2] - current[ix + 2]) * k;
      const wob = Math.sin(t * 0.8 + i * 0.013) * 0.04;
      dummy.position.set(current[ix], current[ix + 1] + wob, current[ix + 2]);
      dummy.rotation.set(0, 0, formation === 'helix' ? t * 0.3 + i : 0);
      const s = punched[i] ? 1 : 0.7;
      dummy.scale.set(s, s, s);
      dummy.updateMatrix();
      m.setMatrixAt(i, dummy.matrix);
      if (punched[i]) {
        const pulse = 0.55 + 0.45 * Math.sin(t * 2 + i * 0.7);
        tmp.copy(i % 5 === 0 && accent > 0 ? SODIUM : colorA).multiplyScalar(0.5 + pulse * 0.9);
      } else {
        tmp.copy(colorB).multiplyScalar(0.8);
      }
      m.setColorAt(i, tmp);
    }
    m.instanceMatrix.needsUpdate = true;
    if (m.instanceColor) m.instanceColor.needsUpdate = true;
    // parallax
    const g = m.parent!;
    g.rotation.y += ((pointer.x * 0.18) - g.rotation.y) * 0.04;
    g.rotation.x += ((-pointer.y * 0.1) - g.rotation.x) * 0.04;
    if (formation === 'helix' || formation === 'ring') g.rotation.z = Math.sin(t * 0.1) * 0.05;
  });

  return (
    <group>
      <instancedMesh ref={mesh} args={[undefined, undefined, N]} frustumCulled={false}>
        <boxGeometry args={[0.07, 0.17, 0.02]} />
        <meshBasicMaterial toneMapped={false} transparent opacity={0.92} />
      </instancedMesh>
    </group>
  );
}

export default function Field3D({ formation, accent = 0 }: { formation: Formation; accent?: number }) {
  return (
    <div className="canvas-layer" aria-hidden>
      <Canvas
        // The layer ignores the pointer so clicks reach the page; parallax listens on the document.
        eventSource={document.documentElement}
        eventPrefix="client"
        dpr={[1, 1.6]}
        camera={{ position: [0, 0, 9], fov: 52 }}
        gl={{ antialias: true, alpha: true, powerPreference: 'high-performance' }}
      >
        <fog attach="fog" args={['#060709', 7, 22]} />
        <Holes formation={formation} accent={accent} />
      </Canvas>
    </div>
  );
}
