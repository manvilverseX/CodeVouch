# Phase 1 Update — Swarna (Frontend Workspace & OpenAPI Types)

## Commit SHA
- Branch: `feat/swarna-phase1`
- Original Phase 1 UI implementation commit: `5e8222d` (`5e8222d1190699d152428160082bece6d63f4f64`, `feat(frontend): implement Phase 1 workspace UI`)
- Merge commit bringing `origin/main` (`a19ef9e`) and `docs/openapi.json`: `abe3c2f` (`Merge remote-tracking branch 'origin/main' into feat/swarna-phase1`)
- Pending Phase 1 completion commit (added after `abe3c2f`): OpenAPI type generation, API type aliases, and this report (`reports/Phase1_Update_Swarna.md`).

## Files changed

### Committed in `5e8222d` (Phase 1 UI implementation)
- `frontend/.gitkeep` *(deleted)* — Removed placeholder file after adding frontend components and mock data.
- `frontend/src/app/page.tsx` — Updated `HomePage` layout to render `CodeWorkspace` with Mock Demo Mode badge and API base URL pill.
- `frontend/src/components/CodeWorkspace.tsx` — Interactive Phase 1 workspace combining the 3-Stage Evidence Chain stepper, sample/upload selector, Monaco `CodeEditor`, and reusable UI state controls (`ready`, `loading`, `empty`, `invalid`).
- `frontend/src/components/SampleSelector.tsx` — Preset COBOL selector (`VALENGN.cbl`, `INTCALC.cbl`) and browser `.cbl` upload control with validation.
- `frontend/src/components/StageStepper.tsx` — Reusable 3-stage evidence chain stepper (`Understand`, `Validate & Lock In Behaviour`, `Translate & Compare`).
- `frontend/src/components/WorkspaceStates.tsx` — Reusable `ReadyState`, `LoadingState`, `EmptyState`, and `InvalidInputState` components (matching C9 `ErrorEnvelope` fields).
- `frontend/src/data/mock-samples.ts` — Local mock COBOL sample excerpts (`VALENGN.cbl`, `INTCALC.cbl`), stage definitions, and sample C9 error payload (`MOCK_INVALID_INPUT_C9_ENVELOPE`).

### Added for Phase 1 OpenAPI typing & handoff
- `frontend/src/types/api.d.ts` — Auto-generated OpenAPI TypeScript declarations (886 lines) produced directly from `docs/openapi.json` via `openapi-typescript 7.13.0`.
- `frontend/src/lib/api-types.ts` — Pure type aliases (52 lines) re-exporting `paths`, `operations`, and `components['schemas']` types from `@/types/api` without duplicating or manually redefining contracts.
- `reports/Phase1_Update_Swarna.md` — Phase 1 frontend completion and handoff report.

## Contracts touched
- `docs/openapi.json` was **read only, not modified**; no backend files were modified.
- Generated declarations in `frontend/src/types/api.d.ts` and aliased in `frontend/src/lib/api-types.ts` cover:
  - **System & Errors:** `AppEnv`, `HealthResponse`, `ErrorDetail`, `ErrorEnvelope`, `HTTPValidationError`, `ValidationError`
  - **Runs & Unified Stage Execution:** `FaultMode`, `RunStatus`, `CreateRunRequest`, `RunExecuteRequest`, `RunExecuteResponse`, `RunResponse`, `TokenLedgerEntry`
  - **Stage 1 (Business-Rule Extraction):** `RuleCategory`, `SourceLineRange`, `SourceLocation`, `ExtractedRule`
  - **Stage 2 (Characterization & Parity):** `FixtureOrigin`, `FixtureSplit`, `CanonicalFixture`, `DiffKind`, `FieldDiff`, `OutputChannel`, `ParityVerdict`, `ParityResult`
  - **Stage 3 (Java Translation & Review):** `ChangeReviewState`, `ReviewAction`, `ChangeUnit`, `ChangeListResponse`, `ChangeReviewRequest`, `ChangeReviewResponse`
  - **Audit:** `AuditEvent`, `AuditTrailResponse`
- **Actual OpenAPI endpoints and unified stage execution workflow (`docs/openapi.json`):**
  - `GET /api/health` — Backend health and service status (`HealthResponse`).
  - `POST /api/runs` — Create a run (`CreateRunRequest` → `201 RunResponse` / `404, 422 ErrorEnvelope`).
  - `GET /api/runs` — List runs (`RunResponse[]`).
  - `GET /api/runs/{run_id}` — Fetch run state including `rules`, `changes`, `parity_results`, `token_ledger`, `repair_attempts`, and audit summary (`RunResponse`).
  - `POST /api/runs/{run_id}/execute` — Unified pipeline execution endpoint covering Stages 1–3 (`RunExecuteRequest | null` → `200 RunExecuteResponse` returning `run`, Stage 1 `rules: ExtractedRule[]`, and Stage 3 `changes: ChangeUnit[]` with `parity_results: ParityResult[]`). There are no separate `/stage1`, `/stage2`, or `/stage3` execution endpoints.
  - `GET /api/runs/{run_id}/changes` — List reviewable change units for a run (`ChangeListResponse`).
  - `POST /api/runs/{run_id}/changes/{change_id}/review` — Submit human review action (`accept`, `edit`, `reject`) (`ChangeReviewRequest` → `ChangeReviewResponse`).
  - `GET /api/runs/{run_id}/audit` — Fetch verified audit chain (`AuditTrailResponse`).
  - `POST /api/runs/{run_id}/fault-probe` — Exercise C12 fault injection in `dev`/`demo`.

## Tests + real output

### 1. OpenAPI Type Generation
Command from `frontend`:
`npx openapi-typescript ../docs/openapi.json -o src/types/api.d.ts` (exit code `0`)
```text
✨ openapi-typescript 7.13.0
🚀 ../docs/openapi.json → src/types/api.d.ts [215.8ms]
```

### 2. TypeScript Type Check & Next.js Production Build
Commands from `frontend`:
- `npx tsc --noEmit` — **`TSC_EXIT=0`**
- `npm run build` — **`BUILD_EXIT=0`**

```text
> codevouch-frontend@0.1.0 build
> next build

  ▲ Next.js 14.2.35

   Creating an optimized production build ...
 ✓ Compiled successfully
   Linting and checking validity of types ...
   Collecting page data ...
   Generating static pages (0/4) ...
   Generating static pages (1/4) 
   Generating static pages (2/4) 
   Generating static pages (3/4) 
 ✓ Generating static pages (4/4)
   Finalizing page optimization ...
   Collecting build traces ...

Route (app)                              Size     First Load JS
┌ ○ /                                    8.54 kB        95.8 kB
└ ○ /_not-found                          873 B          88.2 kB
+ First Load JS shared by all            87.3 kB
  ├ chunks/117-538f64cff7ebfccd.js       31.7 kB
  ├ chunks/fd9d1056-2f507b3eafef4596.js  53.6 kB
  └ other shared chunks (total)          1.93 kB

○  (Static)  prerendered as static content

TSC_EXIT=0
BUILD_EXIT=0
```

## Known failures
- **Local mock mode only in Phase 1:** `CodeWorkspace.tsx` uses `MOCK_COBOL_SAMPLES` (`VALENGN.cbl`, `INTCALC.cbl`) and `MOCK_INVALID_INPUT_C9_ENVELOPE`; live API requests are not wired in Phase 1.
- **No runtime E2E or ESLint check run in this pass:** Only `npx tsc --noEmit` and `npm run build` (which includes Next.js type and lint validity checks) were executed; live backend integration against a running FastAPI server is deferred to Phase 2.
- **Sandbox boundary note:** `npx openapi-typescript ../docs/openapi.json -o src/types/api.d.ts` required reading outside `frontend/` (resolved outside the `frontend`-scoped sandbox).

## Open CONTRACT QUESTIONs
- `CONTRACT QUESTION for Manvil: docs/openapi.json has no GET endpoint to fetch preset COBOL sample sources/copybooks (e.g., VALENGN.cbl, INTCALC.cbl, ERRCODES.cpy, ACCTREC.cpy), and POST /api/runs (CreateRunRequest) only accepts module (no field or upload endpoint for custom/edited .cbl source text from SampleSelector/CodeEditor).`

## Entry state for next phase
- Branch `feat/swarna-phase1` is synced with `origin/main` (`abe3c2f`), passes `npx tsc --noEmit` (`TSC_EXIT=0`) and `npm run build` (`BUILD_EXIT=0`), and includes generated OpenAPI types (`frontend/src/types/api.d.ts`) and aliases (`frontend/src/lib/api-types.ts`).
- **Phase 2 entry requirements:**
  1. Resolve the open `CONTRACT QUESTION for Manvil` on whether sample COBOL/copybook source retrieval and custom `.cbl` upload/editing will be backed by API endpoints/fields or remain pinned module-name selection.
  2. Build a typed API client using `getApiBaseUrl()` (`frontend/src/lib/api-config.ts`) and types from `frontend/src/lib/api-types.ts`.
  3. Wire `POST /api/runs`, `POST /api/runs/{run_id}/execute`, `GET /api/runs/{run_id}`, `GET /api/runs/{run_id}/changes`, `POST /api/runs/{run_id}/changes/{change_id}/review`, and `GET /api/runs/{run_id}/audit` into the workspace UI, replacing `MOCK_COBOL_SAMPLES` stage previews with live `ExtractedRule`, `ParityResult`, `ChangeUnit`, and `AuditTrailResponse` views.
  4. Verify against a running backend (and regenerate `src/types/api.d.ts` if `docs/openapi.json` changes).
