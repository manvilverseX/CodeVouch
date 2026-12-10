# Phase 4 Update — Swarna (Frontend & Reviewer UX)

## Commit SHA
- Implementation commit: `5278680561f9b91f849734a2b5a9bdc020b72d3f` (`feat(frontend): implement Phase 4 Baseline Showdown dashboard and UI polish`)
- Branch: `feat/swarna-phase4` (branched from `main` at `f7ba118`)

## Files changed
- `frontend/src/lib/api-client.ts` (modified): Added typed `getHealth()` (`GET /api/health`) and `listRuns()` (`GET /api/runs`) helpers using generated `HealthResponse` and `RunResponse` aliases from `frontend/src/lib/api-types.ts`.
- `frontend/src/data/eval-snapshot.ts` (created): Added `EVAL_SNAPSHOT` reflecting the repository snapshot of `eval/RESULTS.md` (`0 of 30` scored runs recorded) and `reports/runs/mutation-intcalc-001.jsonl` (`18/18` COBOL mutants killed, `1.0000` kill rate).
- `frontend/src/components/BaselineShowdownPanel.tsx` (created): Built the Baseline Showdown (`B0` vs. `B1` vs. `B2`) dashboard displaying arm comparison cards, SVG/Tailwind comparison bars for observed parity, tokens/cost, and median wall time, the verified `mutation-intcalc-001` (`18/18`) COBOL mutation panel, honest empty states when live runs are `0/30`, and a failure log panel.
- `frontend/src/components/CodeWorkspace.tsx` (modified): Added top-level workspace tabs (`3-Stage Evidence Chain` | `Baseline Showdown (B0 / B1 / B2)`), baseline arm selector (`B0`/`B1`/`B2`, default `B2`), live run history refresh via `listRuns()`, and `<BaselineShowdownPanel />` integration.
- `reports/Phase4_Update_Swarna.md` (this report, committed separately).

## Contracts touched
- `docs/openapi.json` was NOT modified.
- `backend/`, `samples/`, `docker-compose.yml`, and `eval/` were NOT modified.
- Wired generated OpenAPI types via `frontend/src/lib/api-client.ts` for `GET /api/health` and `GET /api/runs` (`RunResponse[]` with `baseline`, `status`, `parity_results`, `token_ledger`, and `repair_attempts`) alongside existing Phase 2/3 endpoints (`POST /api/runs`, `POST /api/runs/{run_id}/execute`, `GET /api/runs/{run_id}/changes`, `POST /api/runs/{run_id}/changes/{change_id}/review`, `GET /api/runs/{run_id}/audit`, `POST /api/runs/{run_id}/fault-probe`).
- Note: `POST /api/benchmarks/run` exists in `backend/audit/router.py` (`response_model=None`) and is not present in `docs/openapi.json`; the frontend Baseline Showdown aggregates live runs via the documented `GET /api/runs` OpenAPI endpoint combined with the static `eval/RESULTS.md` / `mutation-intcalc-001` snapshot rather than fabricating metrics or calling undocumented routes.

## Tests + real output

### TypeScript check & Next.js production build (`npx tsc --noEmit` + `npm run build` in `frontend/`)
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
┌ ○ /                                    39.1 kB         126 kB
└ ○ /_not-found                          873 B          88.2 kB
+ First Load JS shared by all            87.4 kB
  ├ chunks/117-13166794211b8ad1.js       31.7 kB
  ├ chunks/fd9d1056-492374e25eee495c.js  53.6 kB
  └ other shared chunks (total)          1.98 kB


○  (Static)  prerendered as static content

TSC_EXIT=0
BUILD_EXIT=0
```

### CI & Banned-word check (`python eval/ci_checks.py`)
- Banned-word policy check: PASS (0 matches)

## Known failures
- **Live 5-service Docker runtime & N=5 scored benchmark runs not executed locally:** Docker Desktop is not installed on this machine. Live backend E2E verification, `0/30` -> `30/30` scored `N=5` runs across `B0`/`B1`/`B2`, and recording the backup demo video remain pending for Manvil in Phase 4B on the Docker host.
- **Honest benchmark state at handoff:** `eval/RESULTS.md` currently records `0 of 30` live scored runs (`B0`/`B1`/`B2` show `"Pending Phase 4B live N=5 runs"` until live runs exist in `GET /api/runs`), while displaying the verified `18/18` (`1.0000`) COBOL mutant kill rate from `reports/runs/mutation-intcalc-001.jsonl`.

## Open CONTRACT QUESTIONs
- None blocking Phase 4 frontend merge. Note for Phase 4B/future cleanup: `POST /api/benchmarks/run` in `backend/audit/router.py` currently has `response_model=None` and is omitted from `docs/openapi.json`; exporting it in `docs/openapi.json` (or exposing `GET /api/benchmarks/results`) is optional if direct benchmark triggering from the UI is desired later.

## Entry state for next phase
- Phase 4 frontend implementation (`5278680561f9b91f849734a2b5a9bdc020b72d3f`) and documentation are committed on `feat/swarna-phase4` with `TSC_EXIT=0`, `BUILD_EXIT=0`, zero whitespace errors, and `Banned-word policy check: PASS (0 matches)`.
- Ready for PR review to `main` and Manvil's Phase 4B 5-service Docker live benchmark (`N=5` x 3 arms x 2 modules = `30` runs) + backup demo video recording.
