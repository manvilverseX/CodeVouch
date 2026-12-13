'use client';

import { Canvas, useFrame } from '@react-three/fiber';
import { useEffect, useMemo, useRef } from 'react';
import * as THREE from 'three';

/**
 * Decorative background: the holes of three 80-column punch cards (80 x 12 x 3).
 * Each view rearranges the same holes. The shapes carry no data.
 */
export type Formation = 'cards' | 'helix' | 'split' | 'deck' | 'towers' | 'ring';

const FORMATIONS: Formation[] = ['cards', 'helix', 'split', 'deck', 'towers', 'ring'];
const COLS = 80;
const ROWS = 12;
const CARDS = 3;
const N = COLS * ROWS * CARDS;
const SODIUM = new THREE.Color('#ff8a2a');

const PALETTE: Record<Formation, [string, string]> = {
  cards: ['#8cffa8', '#3a3f46'],
  helix: ['#8cffa8', '#6f8bff'],
  split: ['#8cffa8', '#6f8bff'],
  deck: ['#ece6d8', '#2c3138'],
  towers: ['#8cffa8', '#3a3f46'],
  ring: ['#8cffa8', '#ece6d8'],
};

function rand(i: number): number {
  const x = Math.sin(i * 12.9898 + 78.233) * 43758.5453;
  return x - Math.floor(x);
}

function holePosition(formation: Formation, i: number): [number, number, number] {
  const card = Math.floor(i / (COLS * ROWS));
  const k = i % (COLS * ROWS);
  const col = k % COLS;
  const row = Math.floor(k / COLS);

  switch (formation) {
    case 'cards':
      return [
        (col - COLS / 2) * 0.16 + card * 0.9 + 4.2,
        (ROWS / 2 - row) * 0.34 - card * 0.55 + 0.6,
        -card * 2.2 - 3,
      ];
    case 'helix': {
      const t = (i / N) * Math.PI * 14 + (i % 2 === 0 ? 0 : Math.PI);
      const r = 2.1 + (rand(i) - 0.5) * 0.25;
      return [(i / N - 0.5) * 30, Math.cos(t) * r, Math.sin(t) * r - 3];
    }
    case 'split': {
      const side = card === 0 ? -1 : card === 1 ? 1 : col % 2 === 0 ? -1 : 1;
      const cc = card === 2 ? Math.floor(col / 2) : col;
      return [
        side * (7 + (cc % 40) * 0.13),
        (ROWS / 2 - row) * 0.42 + (cc >= 40 ? -5.4 : 0) + 2.6,
        -3 - (cc % 40) * 0.06 - (card === 2 ? 1.4 : 0),
      ];
    }
    case 'deck': {
      const a = rand(i) * Math.PI * 2;
      const b = Math.acos(2 * rand(i + 999) - 1);
      const r = 5 + rand(i + 77) * 4;
      return [
        r * Math.sin(b) * Math.cos(a) + 6,
        r * Math.cos(b) * 0.6,
        r * Math.sin(b) * Math.sin(a) - 8,
      ];
    }
    case 'towers': {
      // Equal heights on purpose: unequal ones would read as benchmark results.
      const tower = i % 3;
      const idx = Math.floor(i / 3);
      const layers = N / 3 / 16;
      const a = ((idx % 16) / 16) * Math.PI * 2;
      return [
        (tower - 1) * 5 + Math.cos(a) * 1.1,
        -5 + (Math.floor(idx / 16) / layers) * 9,
        Math.sin(a) * 1.1 - 10,
      ];
    }
    case 'ring': {
      const link = i % 8;
      const t = rand(i) * Math.PI * 2;
      const tube = 0.25 * Math.sqrt(rand(i + 5));
      const tt = rand(i + 9) * Math.PI * 2;
      const rr = 1.5 + tube * Math.cos(tt);
      const ly = rr * Math.sin(t);
      const lz = tube * Math.sin(tt);
      const even = link % 2 === 0;
      return [(link - 3.5) * 2.4 + rr * Math.cos(t), even ? ly : lz, (even ? lz : ly) - 9];
    }
  }
}

function layout(formation: Formation): Float32Array {
  const positions = new Float32Array(N * 3);
  for (let i = 0; i < N; i++) {
    positions.set(holePosition(formation, i), i * 3);
  }
  return positions;
}

function Holes({ formation, accent }: { formation: Formation; accent: boolean }) {
  const group = useRef<THREE.Group>(null);
  const mesh = useRef<THREE.InstancedMesh>(null);
  const pointer = useRef({ x: 0, y: 0 });
  const shown = useRef({ formation, since: 0 });

  const targets = useMemo(
    () =>
      Object.fromEntries(FORMATIONS.map((f) => [f, layout(f)])) as Record<Formation, Float32Array>,
    [],
  );
  const current = useRef<Float32Array | null>(null);
  const punched = useMemo(() => Array.from({ length: N }, (_, i) => rand(i * 3.1) < 0.14), []);
  const scratch = useMemo(
    () => ({
      dummy: new THREE.Object3D(),
      a: new THREE.Color(),
      b: new THREE.Color(),
      tmp: new THREE.Color(),
    }),
    [],
  );

  // The canvas sits under the page and takes no pointer events, so listen on the window.
  useEffect(() => {
    const onMove = (event: PointerEvent) => {
      pointer.current.x = (event.clientX / window.innerWidth) * 2 - 1;
      pointer.current.y = 1 - (event.clientY / window.innerHeight) * 2;
    };
    window.addEventListener('pointermove', onMove, { passive: true });
    return () => window.removeEventListener('pointermove', onMove);
  }, []);

  useFrame((state, rawDelta) => {
    const m = mesh.current;
    const g = group.current;
    if (!m || !g) {
      return;
    }
    const pos = (current.current ??= new Float32Array(targets[formation]));
    const frames = Math.min(rawDelta, 0.1) * 60;
    const t = state.clock.elapsedTime;
    if (shown.current.formation !== formation) {
      shown.current = { formation, since: t };
    }
    const elapsed = t - shown.current.since;
    const target = targets[formation];
    const { dummy, a, b, tmp } = scratch;
    a.set(PALETTE[formation][0]);
    b.set(PALETTE[formation][1]);
    const moving = 1 - Math.pow(1 - 0.06, frames);
    const waiting = 1 - Math.pow(1 - 0.004, frames);

    for (let i = 0; i < N; i++) {
      // Staggered wave: columns leave one after another.
      const delay = ((i % COLS) / COLS) * 0.9 + rand(i) * 0.4;
      const k = elapsed > delay ? moving : waiting;
      const ix = i * 3;
      pos[ix] += (target[ix] - pos[ix]) * k;
      pos[ix + 1] += (target[ix + 1] - pos[ix + 1]) * k;
      pos[ix + 2] += (target[ix + 2] - pos[ix + 2]) * k;
      dummy.position.set(pos[ix], pos[ix + 1] + Math.sin(t * 0.8 + i * 0.013) * 0.04, pos[ix + 2]);
      dummy.rotation.set(0, 0, formation === 'helix' ? t * 0.3 + i : 0);
      dummy.scale.setScalar(punched[i] ? 1 : 0.7);
      dummy.updateMatrix();
      m.setMatrixAt(i, dummy.matrix);

      if (punched[i]) {
        const pulse = 0.55 + 0.45 * Math.sin(t * 2 + i * 0.7);
        tmp.copy(accent && i % 5 === 0 ? SODIUM : a).multiplyScalar(0.5 + pulse * 0.9);
      } else {
        tmp.copy(b).multiplyScalar(0.8);
      }
      m.setColorAt(i, tmp);
    }
    m.instanceMatrix.needsUpdate = true;
    if (m.instanceColor) {
      m.instanceColor.needsUpdate = true;
    }

    const ease = 1 - Math.pow(1 - 0.04, frames);
    g.rotation.y += (pointer.current.x * 0.18 - g.rotation.y) * ease;
    g.rotation.x += (-pointer.current.y * 0.1 - g.rotation.x) * ease;
    const sway = formation === 'helix' || formation === 'ring' ? Math.sin(t * 0.1) * 0.05 : 0;
    g.rotation.z += (sway - g.rotation.z) * ease;
  });

  return (
    <group ref={group}>
      <instancedMesh ref={mesh} args={[undefined, undefined, N]} frustumCulled={false}>
        <boxGeometry args={[0.07, 0.17, 0.02]} />
        <meshBasicMaterial toneMapped={false} transparent opacity={0.92} />
      </instancedMesh>
    </group>
  );
}

export default function PunchCardField({
  formation,
  accent = false,
}: {
  formation: Formation;
  accent?: boolean;
}) {
  return (
    <div className="cv-field" aria-hidden="true">
      <Canvas
        dpr={[1, 1.6]}
        camera={{ position: [0, 0, 9], fov: 52 }}
        gl={{ antialias: true, alpha: true }}
        style={{ pointerEvents: 'none' }}
      >
        <fog attach="fog" args={['#060709', 7, 22]} />
        <Holes formation={formation} accent={accent} />
      </Canvas>
    </div>
  );
}
