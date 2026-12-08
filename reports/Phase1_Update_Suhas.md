# Phase 1 Update — Suhas (Eval Harness, Audit & CI Guardrails)

## Commit SHA
- **Branch:** `feat/suhas-phase1`
- **Base `main` SHA:** `d882e0cdcdf0ec713cacfd92897b03dffaf47f38`
- **Working Tree Status:** All Phase 1 deliverables verified locally; awaiting explicit commit/push sign-off.

## Files changed
- `.github/workflows/ci.yml` — GitHub Actions workflow running banned-word policy scan, pinned `samples/` SHA-256 integrity check, secret scan, Alembic single-head check + migration, conditional OpenAPI drift check, and `pytest`.
- `backend/audit/__init__.py` — Public audit & fault-injection exports.
- `backend/audit/_contracts.py` — Imports `AuditEvent`, `ErrorDetail`, `ErrorEnvelope`, `FaultMode`, `GroundTruthRule`, and `RuleCategory` directly from `backend.core.contracts` when merged, with a field-identical fallback for standalone branch execution (zero files touched in `backend/core/`).
- `backend/audit/alembic.ini` — Single-head Alembic configuration pointing to `backend/audit/migrations`.
- `backend/audit/db.py` — SQLAlchemy `AuditEventRow` model, engine/session factory, and `assert_not_pagila_url()` guard enforcing `C7`.
- `backend/audit/faults.py` — Deterministic `C12` fault injection (`CODEVOUCH_FAULT` env + `X-CodeVouch-Fault` header via `contextvars`, active strictly in `APP_ENV=dev|demo`, supporting `429x3|503x1|timeout|bad_json|prompt_injection`).
- `backend/audit/ledger.py` — Shared `append_event()`, `canonical_json()`, `compute_event_hash()`, `get_run_audit_events()`, and `verify_audit_chain()` enforcing `C8`.
- `backend/audit/migrations/env.py` — Dynamic `APP_DATABASE_URL` migration runner enforcing `C7` (`pagila_sandbox` guard).
- `backend/audit/migrations/script.py.mako` — Alembic revision template.
- `backend/audit/migrations/versions/0001_create_audit_events.py` — Single-head migration (`0001_audit_events`) creating `audit_events` with `(run_id, seq)` uniqueness and index.
- `backend/audit/router.py` — `GET /api/runs/{run_id}/audit` (`AuditTrailResponse`), `POST /api/runs/{run_id}/fault-probe`, and `register_audit_routes(app)` helper for one-line mounting in `backend/core/`.
- `backend/audit/tests/test_audit_and_faults.py` — Automated tests for `C7` Alembic single-head + `pagila_sandbox` block, `C8` canonical JSON + tamper detection, and `C12` `429x3` recovery + `prod` ignore guard.
- `eval/PROTOCOL.md` — Pre-registered `B0/B1/B2` benchmark protocol, `C6` ground-truth co-labelling rule, `C14` mutation testing design, `C15` held-out split rule, and `N=5` reporting policy.
- `eval/ci_checks.py` — Cross-platform Python stdlib CI checks (prohibited-term grep, LF-normalized SHA-256 check on `samples/cobol-banking-masterclass/`, and secret scan).
- `eval/pricing.json` — Pinned Gemini model token rates as decimal strings (`checked: "2026-12-08"`), aligned with `gemini_client.py`.
- `eval/samples_sha256.json` — LF-normalized SHA-256 manifest for all 15 pinned files in `samples/cobol-banking-masterclass/` (`bb4b386454bfca0335889f2047b0c6c7bbde6abb`).
- `eval/tests/test_ci_checks.py` — Automated tests verifying live-repo CI pass plus positive detection of prohibited terms, tampered sample files, and leaked secrets.
- `samples/LICENSES.md` — Updated with upstream SHA `bb4b386454bfca0335889f2047b0c6c7bbde6abb` for `brookejlacey/cobol-banking-masterclass` and `aws-samples/aws-mainframe-modernization-carddemo` (`Apache-2.0`).

## Contracts touched
- **Zero edits** to `backend/core/contracts.py`.
- Consumed `C7` (Alembic single head, `pagila_sandbox` exclusion), `C8` (`AuditEvent`, canonical JSON SHA-256 chain), `C9` (`ErrorDetail`, `ErrorEnvelope`), and `C12` (`FaultMode`).
- Added `AuditTrailResponse` in `backend/audit/router.py` wrapping `list[AuditEvent]` for `GET /api/runs/{run_id}/audit` (ready to move into `backend/core/contracts.py` during end-of-project merge if Swarna needs it in `/openapi.json`).

## Tests + real output
1. **Alembic single-head & migration check:**
   ```text
   0001_audit_events (head)
   INFO  [alembic.runtime.migration] Running upgrade  -> 0001_audit_events, Create audit_events table (single Alembic head for C7/C8).
   0001_audit_events (head)
   ```
2. **CI guardrails (`python eval/ci_checks.py`):**
   ```text
   [PASS] Banned-word policy check
   [PASS] Pinned samples SHA-256 check
   [PASS] Secret scan
   ```
3. **Full test suite (`python -m pytest -v`):**
   ```text
   backend/audit/tests/test_audit_and_faults.py::test_alembic_single_head_and_upgrade_downgrade PASSED
   backend/audit/tests/test_audit_and_faults.py::test_c7_rejects_pagila_sandbox_url PASSED
   backend/audit/tests/test_audit_and_faults.py::test_c8_canonical_json_sorts_keys_formats_decimals_and_rejects_floats PASSED
   backend/audit/tests/test_audit_and_faults.py::test_c8_hash_chain_and_get_audit_endpoint_detects_tampering PASSED
   backend/audit/tests/test_audit_and_faults.py::test_c12_fault_injection_429x3_recovers_via_header_and_env PASSED
   eval/tests/test_ci_checks.py::test_live_repository_passes_all_ci_checks PASSED
   eval/tests/test_ci_checks.py::test_banned_words_detector_flags_all_four_patterns PASSED
   eval/tests/test_ci_checks.py::test_samples_sha256_check_detects_tampering_and_extra_files PASSED
   eval/tests/test_ci_checks.py::test_secret_scanner_detects_env_files_and_api_keys PASSED
   eval/tests/test_ci_checks.py::test_pricing_json_uses_decimal_strings_and_has_checked_date PASSED
   10 passed in 1.73s
   ```

## Known failures
- **Known test gaps (Phase 1):**
  - Alembic migration was verified locally on SQLite; Postgres migration verification awaits `docker-compose.yml` merge.
  - `X-CodeVouch-Fault: 429x3` recovery was verified against `backend/audit/faults.py`'s harness (`execute_with_fault`); end-to-end integration against Manvil's `GeminiClient.generate` awaits `feat/manvil-phase1` merge.
  - `eval/pricing.json` rates are aligned with `backend/core/gemini_client.py` and should be cross-checked against live `ai.google.dev` rates before Phase 4 scored runs.

## Open CONTRACT QUESTIONs
- `CONTRACT QUESTION for Manvil:`
  1. During final integration, please confirm promoting `AuditTrailResponse` (`run_id`, `verified`, `event_count`, `head_hash`, `tamper_detail`, `events: list[AuditEvent]`) into `backend/core/contracts.py` and calling `register_audit_routes(app)` in your FastAPI entrypoint so `/openapi.json` exposes `GET /api/runs/{run_id}/audit` for Swarna's generated TypeScript types.
  2. Please confirm passing `get_active_fault()` into `GeminiClient.generate(..., fault=get_active_fault())`, aligning `GeminiClient._resolve_active_fault()` to fail closed when `APP_ENV` is unset (currently defaults to `"dev"`), and reading `eval/pricing.json` as the single source of truth for token rates.
  3. Please confirm storing `head_hash` and `event_count` on `RunResponse` (or `reports/runs/<run_id>.jsonl`) and passing them to `GET /api/runs/{run_id}/audit?expected_head_hash=...&expected_count=...` to detect tail-truncation.

## Entry state for next phase
- Alembic audit DB (`0001_audit_events`), `append_event()` SHA-256 chain, `GET /api/runs/{run_id}/audit`, `X-CodeVouch-Fault` / `CODEVOUCH_FAULT` middleware & retry harness, `eval/PROTOCOL.md`, `eval/pricing.json`, `samples/LICENSES.md`, and CI guardrails are complete and passing `10/10` tests.
- Ready for **Phase 2 (`feat/suhas-phase2`)**: `B0` (one-shot) and `B1` (compiler-error retry) baselines in `eval/`, `POST /api/benchmarks/run` writing `reports/runs/<run_id>.jsonl`, `VALENGN.cbl` ground-truth co-labelling (`C6`), and the Stage 1 Precision/Recall adjudication script.
