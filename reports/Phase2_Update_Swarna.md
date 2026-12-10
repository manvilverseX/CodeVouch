# Phase 2 Update — Swarna (Live Execution & Per-Change Review Workspace)

## Commit SHA
- Branch: `feat/swarna-phase2`
- Phase 2 frontend implementation commit SHA: `b6199583ace19a13ea99c415d43a096f95c8df5a` (`b619958`, `feat(frontend): complete Phase 2 live review workspace`)
- Prior Phase 2 hygiene commit: `730a3c413c69faa4719c277e63814a23eb391132` (`730a3c4`, `chore: ignore TypeScript build cache`)
- Phase 1 foundation merged into `feat/swarna-phase2`: `ec74c5a` (`feat(frontend): generate API types and complete Phase 1`)
- Documentation commit for this report: created immediately after `b6199583ace19a13ea99c415d43a096f95c8df5a` (leaving the implementation commit unchanged).

## Files changed
All nine Phase 2 frontend implementation files committed in `b6199583ace19a13ea99c415d43a096f95c8df5a` (working tree confirmed clean afterward):
- `frontend/src/app/page.tsx` — Replaced `Mock Demo Mode` pill with `Live Backend Mode` and client-resolved `ApiEndpointBadge`.
- `frontend/src/components/ApiEndpointBadge.tsx` — Client-only API base URL badge using `getApiBaseUrl()` without exposing SSR internal Docker URLs in browser state.
- `frontend/src/components/CodeWorkspace.tsx` — Live run orchestration (`createRun` → `executeRun`), module selection (`VALENGN`, `INTCALC`), `enable_repair` toggle, duplicate-submission prevention (`inFlightRef`, `reviewInFlightIdsRef`), independent per-change review state (`reviewStates`), post-review changes + audit refresh, and dynamic `StageStepper` status wiring.
- `frontend/src/components/SampleSelector.tsx` — Restricted selection to bundled read-only `VALENGN` and `INTCALC` modules; removed custom `.cbl` upload UI and `Local Mock` labels.
- `frontend/src/components/StagePanels.tsx` — Implemented `Stage1RulesPanel` (`ExtractedRule`), `Stage2ParityPanel` (`ParityResult`, `FieldDiff`, `TokenLedgerEntry`, `summarizeParityResults`), `Stage3TranslationPanel`, `ChangeUnitReviewCard` (independent `Accept` / `Edit` / `Reject`, Java `CodeEditor`, client validation, individual loading/success/error states), and `AuditTrailResponse` viewer.
- `frontend/src/components/StageStepper.tsx` — Added `pendingStages`, `errorStages`, and `stageStatusLabels` driven by actual backend outputs.
- `frontend/src/components/WorkspaceStates.tsx` — Updated `ReadyState` / `EmptyState` copy and generalized `InvalidInputState` for real HTTP `404`/`422`/`502`/network error envelopes and scoped retry triggers.
- `frontend/src/data/mock-samples.ts` — Replaced truncated mock snippets and `MOCK_INVALID_INPUT_C9_ENVELOPE` with full bundled read-only `VALENGN.cbl` (447 lines) and `INTCALC.cbl` (614 lines) sources (`BUNDLED_COBOL_SAMPLES`) and `EVIDENCE_STAGES`.
- `frontend/src/lib/api-client.ts` — Centralized typed `fetch` client (`ApiClientError`, `createRun`, `executeRun`, `listRunChanges`, `reviewChange`, `getRunAudit`) importing generated OpenAPI types from `frontend/src/lib/api-types.ts` and `getApiBaseUrl()` from `frontend/src/lib/api-config.ts`.
- `reports/Phase2_Update_Swarna.md` — This Phase 2 frontend completion report.

## Contracts touched
- **`docs/openapi.json` and backend files were NOT modified.**
- Consumed existing generated OpenAPI types (`frontend/src/types/api.d.ts` and `frontend/src/lib/api-types.ts`) with zero handwritten DTOs across five wired endpoints in `frontend/src/lib/api-client.ts`:
  - `POST /api/runs` (`createRun`: `CreateRunRequest` → `RunResponse`)
  - `POST /api/runs/{run_id}/execute` (`executeRun`: `RunExecuteRequest | null` → `RunExecuteResponse`)
  - `GET /api/runs/{run_id}/changes` (`listRunChanges` → `ChangeListResponse`)
  - `POST /api/runs/{run_id}/changes/{change_id}/review` (`reviewChange`: `ChangeReviewRequest` → `ChangeReviewResponse`)
  - `GET /api/runs/{run_id}/audit` (`getRunAudit` with `limit`, `offset`, `expected_head_hash`, `expected_count` → `AuditTrailResponse`)
- **OpenAPI / runtime error-response discrepancies noted:**
  - `docs/openapi.json` declares `422: HTTPValidationError` on `GET /api/runs/{run_id}/changes` and `GET /api/runs/{run_id}/audit`, whereas `backend/core/app.py`'s `RequestValidationError` handler returns `ErrorEnvelope`.
  - `GET /api/runs/{run_id}/audit` in `backend/audit/router.py` can return `400 INVALID_RUN_ID` and `404 RUN_NOT_FOUND` (`ErrorEnvelope`), which are not listed in `docs/openapi.json`'s `responses` for that route.
  - `api-client.ts` parses both `ErrorEnvelope` and `HTTPValidationError` `detail[]` safely while preserving HTTP status.

## Tests + real output

### 1. TypeScript Check & Next.js Production Build (Static / Build Tooling)
Executed from `frontend/` after the final Phase 2 implementation edit:
- `npx tsc --noEmit` — **`TSC_EXIT=0`** (0 errors)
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
┌ ○ /                                    25 kB           112 kB
└ ○ /_not-found                          873 B          88.2 kB
+ First Load JS shared by all            87.4 kB
  ├ chunks/117-0ed36c50e9a18f65.js       31.7 kB
  ├ chunks/fd9d1056-e70a490eb02719dc.js  53.6 kB
  └ other shared chunks (total)          1.98 kB

○  (Static)  prerendered as static content

TSC_EXIT=0
BUILD_EXIT=0
```

### 2. Static Regression & Git Hygiene Checks
- Banned-word scan (`certif|guarantee|proven equivalent|proves equivalence`) across `frontend/src`: **0 matches**.
- Custom upload (`type="file"`) scan across `frontend/src`: **0 matches**; only `VALENGN` and `INTCALC` are selectable.
- `frontend/src/components/CodeEditor.tsx` confirmed unchanged (`dynamic(() => import('@monaco-editor/react'), { ssr: false })`).
- `git diff --check`: exited `0` with no whitespace errors.

### 3. Live Backend Integration Status
- **Live backend E2E testing was NOT performed.** Local Docker Desktop (`docker` CLI), backend Python `.venv`, `cobc`, and `.env` / `GEMINI_API_KEY` were unavailable on the workstation, and `http://localhost:8000/api/health` timed out.
- **Manvil will run the five-service Docker integration test (`db`, `backend`, `frontend`, `sandbox-cobol`, `sandbox-java`) after the PR is opened.**

## Known failures
- **Live runtime verification pending:** End-to-end browser execution (`POST /api/runs` → `POST /api/runs/{run_id}/execute` → Stage 1/2/3 rendering → `Accept`/`Edit`/`Reject` review & re-verification → `listRunChanges` → `getRunAudit`) has not been executed against a running backend yet.
- **Unresolved `compare_legacy` backend behavior:** `backend/core/app.py` currently invokes `translate_and_verify` and `reverify_change` with default `compare_legacy=False`, so a backend `match` verdict reflects `sandbox-java` execution without confirmed GnuCOBOL comparison. To avoid misrepresenting execution success as confirmed COBOL-vs-Java parity, the UI applies the **"Legacy Compare Unconfirmed"** safeguard (`Match (N) · Unconfirmed` on `StageStepper` and explicit distinction notices in `Stage2ParityPanel` and `ParityResultList`).

## Open CONTRACT QUESTIONs
- `CONTRACT QUESTION for Manvil: (1) backend/core/app.py currently leaves compare_legacy=False in execute_run and reverify_change, and docs/openapi.json does not expose whether legacy comparison ran on ParityResult/RunResponse — confirm when compare_legacy=True will be enabled for live COBOL-vs-Java parity; (2) docs/openapi.json declares 422 HTTPValidationError on GET /api/runs/{run_id}/changes and GET /api/runs/{run_id}/audit and omits 400/404 ErrorEnvelope responses on GET /audit despite runtime ErrorEnvelope responses.`

## Entry state for next phase
- Phase 2 frontend implementation is committed on `feat/swarna-phase2` at `b6199583ace19a13ea99c415d43a096f95c8df5a` with a clean working tree (`TSC_EXIT=0`, `BUILD_EXIT=0`, `docs/openapi.json` and `backend/` unmodified).
- After this PR is opened and Manvil runs the five-service Docker integration test, the next phase (`feat/swarna-phase3`) will continue frontend implementation against the generated OpenAPI types (`frontend/src/types/api.d.ts`, `frontend/src/lib/api-types.ts`) and `docs/openapi.json` (Risk Cards, `file:line` Monaco highlights, and `X-CodeVouch-Fault` / `429` recovery UI), validated with local `npx tsc --noEmit` and `npm run build` checks.
