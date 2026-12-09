# Phase 2 Update — Manvil (Team Lead & Core Backend)

## Commit SHA
- Branch: `feat/manvil-phase2`
- Base `main` SHA: `d27a6e4` (rebased onto `4fb5d47`)
- Commit: pending

## Files changed
- `backend/core/contracts.py`
- `backend/audit/router.py`
- `backend/core/gemini_client.py`
- `backend/core/sandbox_client.py`
- `backend/stages/__init__.py`
- `backend/stages/stage1_rules.py`
- `backend/stages/stage3_translate.py`
- `backend/core/app.py`
- `backend/tests/test_gemini_client.py`
- `backend/tests/test_stage1_rules.py`
- `backend/tests/test_stage3_translate.py`
- `backend/tests/test_changes_review.py`
- `reports/Phase2_Update_Manvil.md`

## Contracts touched
- Promoted `AuditTrailResponse` into `backend/core/contracts.py` and updated `backend/audit/router.py` to import it from `backend.core.contracts`.
- Added `audit_head_hash` and `audit_event_count` anchor fields to `RunResponse`.
- Added Phase 2 models: `ExtractedRule` (with `lines`, `comment_claims`, `verified_symbols`, `static_verified`), `ChangeUnit` (with `java_package`, `java_class`, `evidence_valid`, `updated_at`), `ChangeListResponse`, `ChangeReviewRequest` / `ChangeReviewResponse`, and `RunExecuteRequest` / `RunExecuteResponse`.
- Updated `GeminiClient` to fail closed when `APP_ENV` is unset/empty, default `fault` to `backend.audit.faults.get_active_fault()`, and load token rates from `eval/pricing.json`.

## Tests + real output
- `.\.venv\Scripts\python.exe -m pytest -v`: **31 passed, 1 warning** (`2.97s`), covering contracts, Gemini client, Stage 1 static verification on `VALENGN.cbl`, Stage 3 C16/C1/C3 parity, Per-Change Review state machine (`accept`/`edit`/`reject`), audit anchor verification, and CI checks.
- `.\.venv\Scripts\python.exe eval/ci_checks.py`:
  - `[PASS] Banned-word policy check`
  - `[PASS] Pinned samples SHA-256 check`
  - `[PASS] Secret scan`
- Live `uvicorn` smoke check (`APP_ENV=dev` with SQLite-backed `alembic -c backend/audit/alembic.ini upgrade head`):
  - `GET /api/health` -> `200`
  - `GET /openapi.json` -> `200` (all Phase 2 & audit schemas/paths present)
  - `POST /api/runs` (`{"module": "VALENGN"}`) -> `201` (`pending`)
  - `GET /api/runs/{run_id}/changes` -> `200` (`changes: []`)
  - `GET /api/runs/{run_id}/audit` -> `404` (`RUN_NOT_FOUND` on unexecuted run) and `200` (`verified: True`) after `/execute` & `/review` in `TestClient`.

## Known failures
- Bhuvan's C1 sandbox runner and Swarna's frontend PRs are not yet merged on `main`, so live `sandbox-cobol` / `sandbox-java` Docker execution is verified via mockable C1 transport until merge.
- Docker Desktop / Compose Postgres live verification is still pending.

## Open CONTRACT QUESTIONs
None (Suhas's 3 Phase 1 contract questions are resolved).

## Entry state for next phase
- Ready for PR review and merge into `main` so teammates can rebase onto the updated `contracts.py` and `/openapi.json`.
- Phase 3 will implement `INTCALC.cbl` bounded repair loop (max 3 attempts on `split == "repair"`) and prompt-injection guard.
