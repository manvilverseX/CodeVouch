# CONTRACT QUESTIONS for Manvil (from Suhas, Phase 1)

**Branch:** `feat/suhas-phase1` (commit `b27317c`) · **Report:** `reports/Phase1_Update_Suhas.md`
**Status:** Phase 1 audit/CI/eval pieces are built and pass 10/10 tests locally. I did not edit `backend/core/`. Three things below need your decision at merge time.

---

## 1. Put the audit endpoint into your app and contracts
- Move `AuditTrailResponse` (`run_id`, `verified`, `event_count`, `head_hash`, `tamper_detail`, `events: list[AuditEvent]`) from `backend/audit/router.py` into `contracts.py`, so `/openapi.json` shows it and Swarna's TypeScript types include it.
- Call `register_audit_routes(app)` from `backend/audit/router.py` in your FastAPI entrypoint. It adds the `X-CodeVouch-Fault` middleware, the C9 error handler, `GET /api/runs/{run_id}/audit` and the dev-only fault probe.
- **Question:** OK to do both? Who makes the change, you or me after your PR merges?

## 2. Fault injection and pricing in `gemini_client`
- **Pass the header fault through.** Call `GeminiClient.generate(..., fault=get_active_fault())` so a per-request `X-CodeVouch-Fault` reaches the real retry loop.
- **Fail closed when `APP_ENV` is missing.** `GeminiClient._resolve_active_fault` defaults a missing `APP_ENV` to `"dev"`, so faults stay on. My code treats a missing value as off. Please match it.
- **One price table.** Token prices exist in `gemini_client.MODEL_RATES_PER_1M` and in `eval/pricing.json`. Please read `pricing.json` so there is one copy.
- **Note:** my `429x3` recovery test only exercises my own harness (`execute_with_fault`). After merge I will re-test against your real `GeminiClient`.

## 3. Save each run's audit anchor
- Deleting the last audit events is only caught if the caller knows the expected `head_hash` and `event_count`. Today nothing saves them.
- **Question:** can you store both on your run record (or `reports/runs/<run_id>.jsonl`) and pass them to `GET /api/runs/{run_id}/audit?expected_head_hash=...&expected_count=...`?

---

## Smaller checks
- **Trial merge (local only, nothing pushed):** `feat/suhas-phase1` merges cleanly with `origin/feat/manvil-phase1` (head `c88956e`). The combined suite gives 22 passed, and 3 new tests in `backend/audit/tests/test_gemini_integration.py` pass against the real `GeminiClient` (`429x3` recovers on attempt 4, `503x1` on attempt 2, `timeout` raises `GEMINI_TIMEOUT`).
- **Not wired yet in your `app.py`:** it does not call `register_audit_routes(app)`, and `APP_ENV` still defaults to `"dev"` in `_get_app_env` and for `/dev-ui`.
- `samples/LICENSES.md`: I added CardDemo as row #4 and the upstream SHA `bb4b386...`. OK to change this file given the `samples/` hash rule? (My hash check only covers `samples/cobol-banking-masterclass/`.)
- Postgres: I have only run the Alembic migration on SQLite. I will run it on the compose `db` once `docker-compose.yml` is merged.
- Prices in `eval/pricing.json` match your client and third-party summaries. I have not read Google's official page.
