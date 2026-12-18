Before you start: unzip `codevouch-preview-src.zip` (the "Chain of Custody" preview, a standalone Next.js app with mock data) into `./design-ref/` at the repo root. Then paste everything below into Claude Code.

---

You are porting a finished UI design into this repo's real frontend. The design reference is a complete, working Next.js 14 app in `./design-ref/` (mock data only). The target is `./frontend/` (real app wired to the backend through `src/lib/api-client.ts` and the generated types in `src/types/api.d.ts`).

GOAL: the real frontend must look, move and flow EXACTLY like `design-ref`. Same layout, same 3D background, same animations, same fonts, same colours, same screens and interactions. The only difference is that it uses real backend data instead of `design-ref/src/lib/mock.ts`.

HARD RULES
1. Port, do not reinterpret. Copy design-ref's components and CSS verbatim wherever possible: `Field3D.tsx`, `fx.tsx` (Scramble, RiseLines, Count, SplitFlap, Tilt, Reticle), `App.tsx` shell, every file in `components/views/`, `app/globals.css` (all ~1,300 lines, including the "Legibility pass" block at the end) and `app/layout.tsx` fonts (Big Shoulders Display, Archivo, IBM Plex Mono, Instrument Serif). Do not "simplify", do not convert the CSS to Tailwind, and do not drop any effect because it seems decorative.
2. Do NOT delete existing functionality. Before writing code, list every feature in the current frontend: every API call in `api-client.ts`, the health badge, sample/module selector, run creation and execute, stage panels, risk cards, fault probe/recovery panel, baseline showdown, audit trail and its verify, per-change review (accept / edit / reject with the C9 state machine and typed reasons), and the Monaco editor with file:line decorations. Map each one to the design-ref screen where it will live (Intake, Run, Trace, Review, Baseline, Ledger). Anything with no obvious home goes into the closest screen, styled with design-ref's classes. Show me this mapping table first, then implement.
3. Do not touch anything outside `frontend/`. No backend changes.
4. Keep these effects working exactly as in design-ref:
   - The fixed full-screen R3F punch-card particle field (~2,880 instanced holes) that re-forms into a different formation per screen (cards / helix / split / deck / towers / ring), with mouse parallax and sodium accent pulses on the Trace screen. Keep its legibility scrim, its `opacity: 0.62`, and its right-shifted positions exactly as in design-ref.
   - The film grain, scanlines and vignette overlays.
   - The cursor reticle with coordinates and the hot state over buttons.
   - The left vertical "chain" rail with diamond nodes, the fill line, and `[` / `]` keyboard navigation. Also the hash routing (`#trace` etc.).
   - Blur + rise page transitions (framer-motion AnimatePresence, `mode="wait"`).
   - Giant condensed headline type with outline lines, RiseLines reveals, Scramble text, Count-up numbers, split-flap digits, and Tilt cards.
   - Run screen: the timed stage-by-stage pipeline animation. Drive it from the real `/execute` progress and stage results. If the backend returns everything at once, still play the reveal per stage.
   - Trace screen: the 3D tilted COBOL/Java slabs with SVG threads linking lines, the highlighted diverging line, and the parity board.
   - Review screen: the card deck, stamps, keyboard a/e/r, the Monaco edit dialog, and the reason dialog. Wire these to `POST /changes/{cid}/review`.
   - Baseline screen: the CSS 3D towers, from real runs. Label any number that is not from a scored run as illustrative.
   - Ledger screen: the hash-chain list with verify/tamper demo, from `GET /audit`.
5. Data: replace `mock.ts` usage with `api-client.ts` calls and `api.d.ts` types. Keep loading, empty and error states, styled in design-ref's language. Keep the "Mock data" pill only when a value really is mock.
6. Dependencies: add `three@^0.170`, `@react-three/fiber@^8.17`, `framer-motion@^11.15` and `@types/three`. Load Field3D with `next/dynamic(..., { ssr: false })`. If anything 3D is missing, fail loudly. Never silently render nothing.
7. Banned words anywhere in UI copy or docs: certif*, guarantee*, "proven equivalent", "proves equivalence".

VERIFY BEFORE YOU SAY DONE
- Run `npm run build` in `frontend/` and fix all type errors.
- Run the app and open every screen side by side with `design-ref` (`cd design-ref && npm i && npm run dev -- -p 3001`). Screenshot both and compare. Background motion, fonts, colours, rail, transitions and per-screen effects must match. List any difference and fix it.
- Confirm every feature from your mapping table still works against the backend.
- Work on a new git branch, and commit in small steps so anything can be reverted.
