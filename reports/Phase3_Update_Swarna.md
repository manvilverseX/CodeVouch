# Phase 3 Update — Swarna (Per-Change Risk Cards, `file:line` Highlights & Fault UI)

## Commit SHA
- Branch: `feat/swarna-phase3` (cut from updated `main` at `aa72f9b`)
- Phase 3 frontend implementation commit SHA: `d876abfdd31cec6ef7f7190aac8140ad826f43ea` (`d876abf`, `feat(frontend): implement Phase 3 Risk Cards, highlights, and Fault UI`)
- Documentation commit for this report: committed separately on `feat/swarna-phase3` immediately following `d876abfdd31cec6ef7f7190aac8140ad826f43ea`.

## Files changed
- `frontend/src/types/api.d.ts` — Regenerated from updated `docs/openapi.json` via `npx openapi-typescript ../docs/openapi.json -o src/types/api.d.ts` (picked up `ParityVerdict: "skipped"` and `RunExecuteRequest.compare_legacy`).
- `frontend/src/lib/api-client.ts` — Added `ApiRequestOptions` (`faultMode`) sending `X-CodeVouch-Fault` (`C12`) on requests and added `probeFaultRecovery` (`POST /api/runs/{run_id}/fault-probe`).
- `frontend/src/data/mock-samples.ts` — Bundled read-only copybook sources (`ERRCODES.cpy`, `ACCTREC.cpy`, `DATEUTIL.cpy`) alongside `VALENGN.cbl` and `INTCALC.cbl`, plus `resolveBundledSource()` for `.cbl`/`.cpy` line jumps.
- `frontend/src/app/globals.css` — Added Monaco line-highlight and gutter decoration classes (`cv-monaco-line-{info,risk,error}`, `cv-monaco-gutter-{info,risk,error}`).
- `frontend/src/components/CodeEditor.tsx` — Added `highlightedRange` and `highlightTone` props using Monaco `createDecorationsCollection()` and `revealLineInCenter()` while preserving `dynamic(..., { ssr: false })`.
- `frontend/src/components/RiskCard.tsx` — Created Per-Change Risk Card surfacing linked rule IDs, clickable `file:line` chips (including `.cpy` files), covering tests, graceful `"N/A (Not in API)"` for omitted `mutants_killed`, `repair_attempts`, `token_ledger` tokens/cost, and categorized risk flags (money/rounding, dates, I/O, prompt injection).
- `frontend/src/components/FaultRecoveryPanel.tsx` — Created C12 Fault-Trigger & Recovery UI supporting `X-CodeVouch-Fault` (`429x3`, `503x1`, `timeout`, `bad_json`, `prompt_injection`), `POST /api/runs/{run_id}/fault-probe`, exponential-backoff retry countdown, pause/resume, and `Clear Fault & Resume`.
- `frontend/src/components/StagePanels.tsx` — Added clickable `file:line` jump buttons on Stage 1 rules, Stage 2 `FieldDiff.legacy_source` cells, and Stage 3 `RiskCard` integration; added `ParityVerdict: "skipped"` handling and `compare_legacy` status distinction; added C12 prompt-injection audit alert banner.
- `frontend/src/components/CodeWorkspace.tsx` — Added `compare_legacy` execution toggle (`default: true`), wired `FaultRecoveryPanel` + `X-CodeVouch-Fault` recovery retries, and added `.cbl`/`.cpy` file tabs + smooth scroll-to-highlight source inspector.
- `reports/Phase3_Update_Swarna.md` — This Phase 3 completion report.

## Contracts touched
- **`docs/openapi.json` and backend files were NOT modified.**
- Regenerated `frontend/src/types/api.d.ts` directly from `docs/openapi.json` (`openapi-typescript 7.13.0`), adding `ParityVerdict` `"skipped"` and `RunExecuteRequest.compare_legacy` (`boolean`, default `true`).
- Wired `X-CodeVouch-Fault` (`C12`) and `POST /api/runs/{run_id}/fault-probe` using `FaultMode` and `ErrorEnvelope` (`C9`) from `frontend/src/lib/api-types.ts`.
- Omitted optional Risk Card fields (such as `mutants_killed`) degrade gracefully to `"N/A (Not in API)"` / `"0 (Not run)"` without inventing DTO fields.

## Tests + real output

### 1. OpenAPI Type Regeneration
Executed from `frontend/`:
```text
✨ openapi-typescript 7.13.0
🚀 ../docs/openapi.json → src/types/api.d.ts [80ms]
```

### 2. TypeScript Check & Next.js Production Build
Executed from `frontend/` after the final Phase 3 implementation edit:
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
┌ ○ /                                    34.6 kB         122 kB
└ ○ /_not-found                          873 B          88.2 kB
+ First Load JS shared by all            87.4 kB
  ├ chunks/117-13166794211b8ad1.js       31.7 kB
  ├ chunks/fd9d1056-492374e25eee495c.js  53.6 kB
  └ other shared chunks (total)          1.98 kB

○  (Static)  prerendered as static content

TSC_EXIT=0
BUILD_EXIT=0
```

### 3. CI Policy & Secret Checks (`python eval/ci_checks.py`)
- Banned-word policy check: PASS (0 matches)
- Pinned samples SHA-256 check: PASS
- Secret scan: PASS
- `git diff --check`: exited `0` (no whitespace errors).

## Known failures
- **Live Docker E2E deferred to Manvil PR review:** Docker Desktop is not installed on the local Windows workstation, so live 5-service Docker execution (`INTCALC` end-to-end run, `429x3` recovery, `prompt_injection` probe, and live Monaco line jumps from real backend payloads) was verified statically and via `next build` / `tsc --noEmit` rather than against running containers.
- **`INTCALC.cbl` (`C6`) ground-truth co-labelling:** `eval/ground_truth/intcalc_rules.json` is coordinated directly with Suhas and intentionally not bundled in this frontend UI PR.

## Open CONTRACT QUESTIONs
None

## Entry state for next phase
- `feat/swarna-phase3` is pushed to `origin/feat/swarna-phase3` with `TSC_EXIT=0`, `BUILD_EXIT=0`, and `eval/ci_checks.py` passing (`CI_EXIT=0`), ready to open a PR to `main` for Manvil's 5-service Docker integration check.
- After PR merge into `main`, cut `feat/swarna-phase4` from updated `main` to build the Phase 4 Baseline Showdown Charts (`B0` vs. `B1` vs. `B2` using `eval` outputs), final UI polish with Suhas, and the labelled backup demo video.
