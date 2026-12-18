# CodeVouch · "Chain of Custody" UI preview

Standalone, mock-data preview of the CodeVouch reviewer UI. It does not call the backend.

## Run it

```bash
npm install
npm run dev          # http://localhost:3000
```

Static build (what the shared preview link uses):

```bash
PREVIEW_EXPORT=1 npm run build   # writes out/
```

## Screens (rail on the left, or `[` / `]` to walk the chain)

| Hash | Screen | What it shows |
|---|---|---|
| `#intake` | Intake | Hero, module picker (INTCALC / VALENGN) |
| `#run` | Run | Stages 1→2→3 building live, hash seals, comment-vs-code contradiction, repair attempts |
| `#trace` | Trace | COBOL and Java as tilted 3D slabs joined by line-to-line threads; split-flap parity board (C3) |
| `#review` | Review | Card deck: Accept (A), Edit (E, Monaco, re-verifies), Reject (R, typed reason) per C9 |
| `#baseline` | Baseline | B0 / B1 / B2 towers + full table (illustrative numbers) |
| `#ledger` | Ledger | Hash-chained audit log with verify + tamper simulation (C8) |

## Stack

Next.js 14 (app router) · React Three Fiber (background field, ~2,900 instanced punch-card holes that re-form per screen) · Framer Motion · Monaco (`ssr: false`) · next/font: Big Shoulders Display, Archivo (variable width), IBM Plex Mono, Instrument Serif. Plain CSS in `src/app/globals.css`, no Tailwind.

## Merging into `frontend/` later

- `src/lib/types.ts` mirrors contracts C3/C4/C5/C9 for the preview only. Swap every import for the generated `src/types/api.d.ts`.
- `src/lib/mock.ts` is the only data source. Replace with calls to `/api/runs`, `/api/runs/{id}/changes`, `/api/runs/{id}/changes/{cid}/review`, `/api/runs/{id}/audit` via `NEXT_PUBLIC_API_URL`.
- COBOL lines in the mock are verbatim from `samples/cobol-banking-masterclass/INTCALC.cbl` with their real line numbers.
- UI copy follows the project banned-words policy (CI grep).
