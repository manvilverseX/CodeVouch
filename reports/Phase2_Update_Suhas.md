# Phase 2 Update — Suhas (B0/B1 Baselines & VALENGN Ground Truth)

## Commit SHA
- **Branch:** `feat/suhas-phase2` (cut from `feat/suhas-phase1` @ `e15f1b3`, because Phase 1 is not merged into `main` yet)
- **Working tree status:** All Phase 2 work is uncommitted and waiting for sign-off.

## Files changed
- `eval/ground_truth/valengn_rules.json` — 13 `C6` ground-truth rules (`GT-VALENGN-001..013`) labelled from executable statements, with 1-based line spans. Labelled by Suhas only (`agreed: false`); Swarna's independent labels are still pending.
- `eval/adjudicate_stage1.py` — Stage 1 Precision/Recall/F1 scoring. A True Positive needs **both** line overlap and a logged human `semantic_equivalent: true` (`C6`). Also computes pre-reconciliation agreement between two annotators.
- `eval/baselines.py` — `B0` (one-shot, 0 retries) and `B1` (max 3 retries, fed **only** `sandbox-java` compile/runtime errors). Builds a `C16`-packaged prompt (COBOL + `COPY` copybooks), calls the shared `GeminiClient` (`C13`), sends Java to `sandbox-java` (`C1`), computes cost per call from `eval/pricing.json` using `Decimal`, and appends a manifest to `reports/runs/<run_id>.jsonl`.
- `backend/audit/router.py` — Added `BenchmarkRunRequest` + `POST /api/benchmarks/run` (runs B0/B1, writes the `.jsonl` manifest, appends a `benchmark_run_completed` audit event).
- `eval/tests/test_stage1_adjudication.py`, `eval/tests/test_baselines.py` — New tests.

## Contracts touched
- **Zero edits** to `backend/core/contracts.py`.
- Consumed `C1`, `C6`, `C8`, `C9`, `C13`, `C16`.
- New local schema `BenchmarkRunRequest` (`arm: B0|B1`, `module`, `run_id?`, `cases?`) in `backend/audit/router.py`.

## Tests + real output
- `python eval/ci_checks.py` → `[PASS]` banned-word, samples SHA-256, secret scan.
- `.venv/Scripts/python.exe -m pytest -v` (run by Suhas in Git Bash) → `18 passed, 1 skipped, 1 warning in 2.04s`.
  - Skipped: `test_gemini_integration.py` (needs `backend.core.gemini_client`, not merged).
  - Bug found and fixed along the way: `run_baseline()` resolved its runs folder at import time, so tests wrote into the real `reports/runs/`.

## Known failures
- B0/B1 have **not** run live on VALENGN yet: the Gemini client and `sandbox-java` are faked in tests. The exit criterion ("B0 and B1 run on VALENGN") is only partly met.
- `valengn_rules.json` is single-annotator; pre-reconciliation agreement is `null` until Swarna labels.
- Leftover test artifact `reports/runs/api-bench-1.jsonl` (from the bug above) should be deleted before commit.
- The agent's sandbox cannot run `TestClient` tests (local sockets blocked); run the full suite locally.

## Open CONTRACT QUESTIONs
- `CONTRACT QUESTION for Manvil:`
  1. What fields does `GeminiClient.generate()` return for model ID and token counts? `eval/baselines.py` assumes `res.model`, `res.prompt_tokens`, `res.completion_tokens`.
  2. What is the exact `sandbox-java` `/run` request/response body (`C1`)? `baselines.py` assumes request `{module, source, case, kind: "run"}` and response `{exit_code, stderr, compiled}`.
  3. Should `BenchmarkRunRequest` move into `backend/core/contracts.py` so `/openapi.json` exposes it for Swarna?

## Entry state for next phase
- Ground-truth file, adjudication script, B0/B1 runners and `POST /api/benchmarks/run` are in place and tested with fakes.
- Before Phase 3: merge Manvil's `backend/core` + Bhuvan's `sandbox-java`, do one live B0 and B1 run on VALENGN, and reconcile labels with Swarna (`agreed: true`).
