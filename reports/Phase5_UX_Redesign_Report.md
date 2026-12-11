# Phase 5 UX Redesign Report — Swarna

## 1. Phase 5 Objective
Transform the CodeVouch frontend from a dense single-screen console into an editorial, high-craft financial engineering four-view application using a dominant Bordo (`#4A0D14` base, `#6C151E` hero surface, `#560F16` panels) and warm Cream (`#F5DABF`) palette with Forest Green (`#0F3D3A`) status accents, organized around the core verification question:
> *"Does the modernized Java implementation behave like the original COBOL program?"*

while preserving 100% of existing Phases 1–4 technical capabilities, OpenAPI types, and API integrations without touching backend files or contracts.

## 2. Final Four-View Architecture
1. **View 1 — Overview** (`frontend/src/components/OverviewView.tsx`):
   - Seamless hero and module selection canvas over `ArchitecturalBackdrop.tsx` (`/images/hero-ribbed-bg.jpg` fluted copper/Bordo architectural glass texture tinted with `#6C151E` / `#4A0D14` gradients), displaying serif headline `"Modernize with confidence. Verify every change."`, **Start New Verification →** (shimmer + glow) and **View Benchmark Results** CTAs.
   - Staggered symmetrical **VALENGN** (`VALENGN.cbl`, `Walking Skeleton · 447 lines`) and **INTCALC** (`INTCALC.cbl`, `Hero Benchmark · Financial Math · 614 lines`) warm Cream `SpotlightCard`s (`#F5DABF` / `#560F16` buttons) with smooth 3D hover tilt and left-to-right / right-to-left `ScrollReveal`.
   - Minimal footer strip (`GnuCOBOL Sandbox: Ready · Java Runtime: Ready · Audit Trail: Enforced (C1–C16 Contracts)`) and live **Recent Activity** from `GET /api/runs`.
2. **View 2 — Verification Workspace** (`frontend/src/components/VerificationWorkspaceView.tsx`):
   - Focused workspace header with Back to Overview navigation, module pill, active run badge, and quick jump to Results & Evidence.
   - Prominent **Create & Execute** action and **Reset Run** control.
   - Progressive disclosure via a collapsible **Advanced Settings** panel containing the `B0`/`B1`/`B2` baseline selector, `compare_legacy` toggle, `enable_repair` toggle, and full C12 `FaultRecoveryPanel` (auto-surfacing retryable error countdowns if triggered).
   - 3-stage verification stepper (`1. Understand`, `2. Verify`, `3. Review`) and organized **Source Explorer** (`COBOL Source`, `Copybooks`, `Java Translation` tabs) backed by `vs-dark` Monaco (`ssr: false`) and clickable `file:line` highlights.
3. **View 3 — Results & Evidence** (`frontend/src/components/ResultsEvidenceView.tsx`):
   - Clear top-level **Result Summary Verdict** (`Outputs Match`, `Differences Detected`, `Verification Incomplete`, `Execution Failed`, or `Comparison Unavailable`) strictly derived from backend state so Java compilation is never mistaken for COBOL-vs-Java parity.
   - Tabbed evidence navigation across **Comparison Results**, **Extracted Rules**, **Changes & Human Review** (with Per-Change Risk Cards and Accept / Edit + Re-verify / Reject controls), and **Audit Log** (`SHA-256 Cryptographic Audit Log`).
   - Inline **Source Reference Inspector** drawer so clicking any `file:line` target immediately displays highlighted COBOL or copybook source without losing review context, with one-click expansion into the full Source Explorer.
4. **View 4 — Benchmark Analytics** (`frontend/src/components/BaselineShowdownPanel.tsx`):
   - Dedicated Baseline Showdown view comparing `B0`, `B1`, and `B2` arms across observed parity %, tokens & USD cost, median wall time, verified COBOL mutation results (`18/18` in `mutation-intcalc-001`), and honest failure logs.
   - Data provenance cards distinguishing live `GET /api/runs` data, the `eval/RESULTS.md` snapshot (`0 of 30` scored runs), and pending benchmark runs.

## 3. Design System Decisions
- **Bordo, Cream & Forest Green Fluted Architectural System:** Shared `ArchitecturalBackdrop.tsx` (`frontend/public/images/hero-ribbed-bg.jpg` animated in dual counter-drifting GPU wave layers `cv-backdrop-wave-a` / `-b` + vertical scroll parallax + Bordo `#6C151E`/`#4A0D14` tint & obsidian vignettes), smoked translucent Bordo glass panels (`bg-[#560F16]/80 backdrop-blur-md`) across Views 2–4, warm Cream (`#F5DABF`) module cards & CTAs, and Forest Green (`#0F3D3A`) status pills.
- **60/120fps GPU Motion & Unified Choreography (`--cv-ease`):** All views share `--cv-ease: cubic-bezier(0.22, 1, 0.36, 1)` across pure `transform/opacity` `@keyframes heroReveal` (`0/90/180ms`), `@keyframes viewEnter`, `@keyframes creamShimmer` (4.5s + hover sweep), rAF-driven `SpotlightCard.tsx` 3D tilt (without cursor-following white spotlight circles), GPU `ScrollReveal.tsx` (`up` / `left` / `right`), and `TopNavHeader.tsx` scroll compact + GPU `scaleX` progress bar + `animate-ping` beacon.
- **Intentional Dark Editor Contrast:** `@monaco-editor/react` continues to use `theme="vs-dark"` inside hairline-bordered cards for high readability of COBOL, copybooks, and Java source.
- **Zero External Network Font Dependency:** Uses system serif, sans-serif, and monospace stacks so `next build` succeeds cleanly in offline/sandboxed build environments.

## 4. New Navigation Structure
- Added sticky blurred `TopNavHeader` (`sticky top-0 z-50 backdrop-blur-md bg-[#4A0D14]/85`, `frontend/src/components/TopNavHeader.tsx`) switching smoothly across **Overview**, **Verification Workspace**, **Evidence & Audit**, and **Benchmark Analytics** with expanding Cream underlines (`#F5DABF`).
- Shared state stays lifted inside `CodeWorkspace.tsx`, ensuring navigation across views never discards active runs, parity evidence, or pending edits/reviews.
- Consistent breadcrumbs, back links, and active-run quick-jump pills keep judges and developers oriented.

## 5. Components Reused
- `frontend/src/components/CodeEditor.tsx` (SSR-safe `dynamic(..., { ssr: false })` Monaco wrapper + decoration highlights)
- `frontend/src/components/RiskCard.tsx` (Risk flags, rule linkage, clickable `.cbl`/`.cpy` refs, covering tests, tokens/cost, repair count, `N/A` mutation badge)
- `frontend/src/components/FaultRecoveryPanel.tsx` (`X-CodeVouch-Fault` selector, fault probe, backoff countdown, recovery buttons)
- `frontend/src/components/SampleSelector.tsx`
- `frontend/src/components/StageStepper.tsx`
- `frontend/src/components/WorkspaceStates.tsx`
- `frontend/src/components/StagePanels.tsx` (`Stage1RulesPanel`, `Stage2ParityPanel`, `Stage3TranslationPanel`, `summarizeParityResults`, plus shared `AuditTrailSection`)
- `frontend/src/components/BaselineShowdownPanel.tsx`
- `frontend/src/components/ApiEndpointBadge.tsx`
- Untouched infrastructure preserved intact: `frontend/src/lib/api-client.ts`, `frontend/src/lib/api-config.ts`, `frontend/src/lib/api-types.ts`, `frontend/src/types/api.d.ts`, `frontend/src/data/mock-samples.ts`, `frontend/src/data/eval-snapshot.ts`.

## 6. Components Created or Refactored
- **Created:**
  - `frontend/src/components/TopNavHeader.tsx`
  - `frontend/src/components/OverviewView.tsx`
  - `frontend/src/components/VerificationWorkspaceView.tsx`
  - `frontend/src/components/ResultsEvidenceView.tsx`
  - `frontend/src/components/SpotlightCard.tsx`
  - `frontend/src/components/ScrollReveal.tsx`
  - `frontend/src/components/ArchitecturalBackdrop.tsx`
  - `frontend/public/images/hero-ribbed-bg.jpg`
- **Refactored to unified Bordo/Cream design system & 4-view state:**
  - `frontend/src/app/layout.tsx`, `frontend/src/app/globals.css`, `frontend/src/app/page.tsx`
  - `frontend/src/components/CodeWorkspace.tsx`
  - `frontend/src/components/BaselineShowdownPanel.tsx`, `frontend/src/components/StagePanels.tsx`, `frontend/src/components/RiskCard.tsx`, `frontend/src/components/FaultRecoveryPanel.tsx`, `frontend/src/components/SampleSelector.tsx`, `frontend/src/components/StageStepper.tsx`, `frontend/src/components/WorkspaceStates.tsx`, `frontend/src/components/ApiEndpointBadge.tsx`, `frontend/src/components/CodeEditor.tsx`

## 7. Existing Functionality Preserved
- **Module Execution:** One-click `VALENGN` and `INTCALC` run creation and execution (`POST /api/runs` -> `POST /api/runs/{run_id}/execute`).
- **Source Explorer:** COBOL (`VALENGN.cbl`, `INTCALC.cbl`), Copybooks (`ERRCODES.cpy`, `ACCTREC.cpy`, `DATEUTIL.cpy`), and generated Java source exploration with clickable `file:line` decorations.
- **Verification & Review:** Stages 1–3, field-level diffs, independent per-change Accept / Edit (with Java validation + sandbox re-verification) / Reject, required reason when `evidence_valid=false`.
- **Risk Cards & Fault Recovery:** Categorized risk telemetry, honest `N/A` states, all 5 `X-CodeVouch-Fault` scenarios (`429x3`, `503x1`, `timeout`, `bad_json`, `prompt_injection`), prompt-injection guard alert, probe action, and countdown recovery.
- **Audit Log & Benchmarks:** SHA-256 cryptographic audit chain display/refresh plus `B0`/`B1`/`B2` showdown charts, `18/18` mutation snapshot, and honest empty states.

## 8. API Integration Preservation
- `backend/`, `docs/openapi.json`, `eval/`, `samples/`, `docker-compose.yml`, `frontend/src/types/api.d.ts`, `frontend/src/lib/api-types.ts`, `frontend/src/lib/api-config.ts`, and `frontend/src/lib/api-client.ts` were **not modified**.
- All API calls (`getHealth`, `listRuns`, `createRun`, `executeRun`, `listRunChanges`, `reviewChange`, `getRunAudit`, `probeFaultRecovery`) continue using generated OpenAPI types verbatim.
- `getApiBaseUrl()` SSR (`API_INTERNAL_URL`) / browser (`NEXT_PUBLIC_API_URL`) separation remains intact.

## 9. Responsive Improvements
- Sticky navigation wraps cleanly across desktop, tablet, and mobile viewports.
- Organized module grid, collapsible Advanced Settings, responsive diff/audit/runs tables (`overflow-x-auto`), and clean single-column stacking below `lg`/`md` breakpoints.

## 10. Verification Commands and Results
- `npx tsc --noEmit` (from `frontend/`): `TSC_EXIT=0`
- `npm run build` (from `frontend/`): `BUILD_EXIT=0`
  - Static production build succeeded cleanly (`/` `49.8 kB`, `137 kB` First Load JS).
- `python eval/ci_checks.py` (from repo root): `CI_EXIT=0`
  - Banned-word policy check: PASS (0 matches)
  - Pinned samples SHA-256 check: PASS
  - Secret scan: PASS
- `git diff --check`: `DIFF_CHECK_EXIT=0`

## 11. Known Limitations
- **Live backend E2E runtime execution not performed locally:** Docker Desktop and live 5-service backend/sandbox containers are not running in this local environment, so live HTTP round-trips against FastAPI / PostgreSQL / GnuCOBOL / Java sandboxes were verified statically and via TypeScript/build checks rather than executed live.
- **Live benchmark dataset pending Phase 4B:** `eval/RESULTS.md` records `0 of 30` live scored runs; Benchmark Analytics therefore displays honest pending/unavailable states alongside live `GET /api/runs` and the verified `18/18` COBOL mutation snapshot.

## 12. Git Commit Hash
- Base `main`: `91a6baf`
- Branch: `feat/swarna-ux-redesign`
- Implementation commit (4-view architecture): `5cc5ead7640d0055f9230ef2f49c9dc077cb623c` (`feat(frontend): redesign CodeVouch UX for Phase 5`)
- Design system commit (4-view palette alignment): `42a65cc0baf34e1b00710882a70863924364120b` (`feat(frontend): apply burgundy and champagne design system across all views`)
- Interactive polish & exact palette commit: `67378e46bff3fed8633d397f7c0cf040deeec625` (`feat(frontend): add Bordo/Cream palette, SpotlightCard, and ScrollReveal`)
- Scroll-reactive flow lines commit: `64ec2c813b11585ed50e646e306c36491125e588` (`feat(frontend): add scroll-reactive ScrollFlowLines backdrop`)
- Refined natural parallax arcs commit: `608e40cd2d822444f4d8112ad136bedeb81dce4e` (`feat(frontend): refine ScrollFlowLines into natural parallax arcs`)
- Motion & 3D tilt upgrade commit: `19aa95d91ba25742813f027d1db4c6269718240e` (`feat(frontend): upgrade heroReveal, creamShimmer, 3D tilt, and scroll UX`)
- Synchronized 4-view choreography commit: `66d7be1f21524097dc7f1b11315c5098bec614f6` (`feat(frontend): unify motion choreography across all 4 views`)
- Fluted architectural backdrop & smoked glass across all views commit: `ad6e092859b1db96ac9d809068cae960e12d488f` (`feat(frontend): apply fluted architectural backdrop across all views`)
- Wave-animated fluted backdrop & cursor spotlight removal commit: `d9be52341bdfdefc3e0f756b216e87211961915e` (`feat(frontend): wave-animate fluted backdrop and remove cursor spotlight`)
- Subdued backdrop center glare commit: `b88a8bea0050b68145351c8eb24e3c4575463dd9` (`feat(frontend): subdue center glow on fluted wave backdrop`)
- Hero pill badge removal commit: `d3457d37ae59a1bc4970740435be99d081a6b8d5` (`feat(frontend): remove hero pill badge on Overview landing page`)
