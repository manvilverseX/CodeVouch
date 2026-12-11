# Phase 5 UX Redesign Report — Swarna

## 1. Phase 5 Objective
Transform the CodeVouch frontend from a dense single-screen console into a refined four-view application styled with a deep burgundy and warm-champagne editorial palette (`#4B0E16` / `#6E1821` surfaces, `#F5E1C8` accents, serif display hero), organized around the core verification question:
> *"Does the modernized Java implementation behave like the original COBOL program?"*

while preserving 100% of existing Phases 1–4 technical capabilities, OpenAPI types, and API integrations without touching backend files or contracts.

## 2. Final Four-View Architecture
1. **View 1 — Overview** (`frontend/src/components/OverviewView.tsx`):
   - Framed geometric burgundy hero (`"Modernize with confidence. Verify every change."`) with **Start New Verification** and **View Benchmark Results** CTAs.
   - Prominent **VALENGN** (`VALENGN.cbl`, `447 lines`) and **INTCALC** (`INTCALC.cbl`, `614 lines`) cards with one-click **Verify VALENGN** / **Verify INTCALC** and **Inspect source** links.
   - Telemetry footer strip and live **Recent Activity** from `GET /api/runs` with loading, empty, and error states.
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
- **Burgundy & Champagne Enterprise System:** Deep oxblood-burgundy base (`#4b0e16`), geometric crimson hero (`#6e1821` with `cv-hero-grid` texture), subtle translucent wine cards (`#5a131c` with `#f5e1c8/15` hairline borders), warm off-white text (`#fff9f2` / `#e6c6bf`), and warm champagne CTAs (`#f5e1c8` with `#4a0d15` ink).
- **Editorial Hierarchy & Semantic Status:** Serif display headline on Overview paired with crisp sans-serif UI copy, monospace code/ID metadata, and clear emerald/amber/rose status pills.
- **Intentional Dark Editor Contrast:** `@monaco-editor/react` continues to use `theme="vs-dark"` inside hairline-bordered cards for high readability of COBOL, copybooks, and Java source.
- **Zero External Network Font Dependency:** Uses system serif, sans-serif, and monospace stacks so `next build` succeeds cleanly in offline/sandboxed build environments.

## 4. New Navigation Structure
- Added sticky `TopNavHeader` (`frontend/src/components/TopNavHeader.tsx`) switching smoothly across **Overview**, **Verification Workspace**, **Results & Evidence**, and **Benchmark Analytics**.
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
- **Refactored to unified burgundy design system & 4-view state:**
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
  - Static production build succeeded cleanly (`/` `47 kB`, `134 kB` First Load JS).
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
- Design system commit (burgundy & champagne palette across all 4 views): `42a65cc0baf34e1b00710882a70863924364120b` (`feat(frontend): apply burgundy and champagne design system across all views`)
