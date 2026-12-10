# Phase 4 Update — Bhuvan

## Commit SHA

- **Branch:** `feat/bhuvan-phase4`
- **Base commit (`origin/main`):** `04ffcdd` (`04ffcdd75a18ebf9163e5e3a0a41e9a38cfb3316` — `Merge pull request #16 from manvilverseX/feat/bhuvan-phase3`)
- **Current `HEAD`:** `04ffcdd75a18ebf9163e5e3a0a41e9a38cfb3316`
- **Phase 4 commit state:** **Uncommitted and unstaged.** All Bhuvan Phase 4 implementation files, test suites, and this report (`reports/Phase4_Update_Bhuvan.md`) remain uncommitted in the working tree awaiting Manvil's review and staging authorization. No Phase 4 commit SHA exists yet.

## Files changed

### Bhuvan Phase 4 Implementation & Verification Files (Uncommitted / Untracked)

- `backend/stages/stage2_tests.py` — Extended Stage 2 (`validate_rules_against_cobol`, `load_module_cases`, `predict_expectations_from_rules`, `_compare_case_channels`, `_decode_sandbox_output`) to support both `VALENGN` and `INTCALC` through one entry point using `build_valengn_run_request` and `build_intcalc_run_request`, integrated C15 `enforce_repair_split_guard`, R4 `verify_intcalc_rounding`, C4 `normalize_trace_to_jsonl` / `annotate_parity_diffs_with_trace`, strict base64 decoding validation, empty `INTEREST.RPT` flagging (`missing_or_empty`), missing `VALENGN` `RESULT=` marker flagging (`missing_result_marker`), and `LEGACY_ERROR` propagation.
- `backend/sandboxes/gnucobol/runner.py` — Added `MAX_WORKDIR_BYTES` (16 MiB) and `MAX_WORKDIR_FILES` (256) caps, pre-decode encoded payload size checks before `base64.b64decode`, workdir writability probes (`degraded` `/health` reporting), `SandboxKind.MUTATE` rejection (`HTTP 400`), portable `SIGKILL`/`137` handling, `OSError` -> `COMPILE_ERROR`/`RUNTIME_ERROR` handling, and upfront `_build_runtime_env` `AS_OF_DATE` validation (`HTTP 400`) even when entrypoint is absent.
- `backend/sandboxes/gnucobol/valengn_driver.py` — Added `validate_as_of_date(fixture.as_of_date)` enforcement in `load_valengn_case` and strict `None`/newline rejection in `format_valengn_input_line`.
- `backend/sandboxes/java_jacoco/runner.py` — Added `MAX_WORKDIR_BYTES` / `MAX_WORKDIR_FILES` caps, pre-decode length check, `workdir_writable` health reporting, validated `AS_OF_DATE` (`_build_runtime_env` -> validated `env` passed to `_java_sysprops` in `_execute_java` and `_execute_pit`), portable `SIGKILL`/`137` classification, and `OSError` handling.
- `backend/sandboxes/java_jacoco/Dockerfile` — Added `COPY --chown=sandbox:sandbox backend/sandboxes/clock_pinning.py /app/backend/sandboxes/clock_pinning.py` alongside `contracts.py` and `runner.py`.
- `backend/sandboxes/rounding_oracle.py` — Added `_decode_output_b64` with strict `validate=True` base64 decoding and channel-specific `ValueError` context (`stderr`, `INTEREST.RPT`).
- `backend/tests/test_stage2_tests.py` — Added dual-module `INTCALC` Stage 2, C15, R4, C4, and error-propagation tests alongside existing `VALENGN` coverage.
- `backend/tests/test_sandbox_hardening.py` — Added 6 sandbox health, resource-cap, `MUTATE` policy, timeout/OOM/`MAX_OUTPUT_BYTES` truncation, Dockerfile/`docker-compose.yml` hardening inspection, and Stage 2 module-mismatch/rounding-error tests.
- `backend/tests/test_phase4_integration.py` — Added 9 cross-module non-Docker HTTP (`TestClient`) integration tests covering all 9 canonical `VALENGN` fixtures under mocked host clocks, `INTCALC` via `GeminiClient` + `C15` + `R4` + `C4` (exact `INTCALC.cbl:571` and unresolved metadata), sandbox failures/malformed base64/empty `INTEREST.RPT`, and local `javac`/`java` `AS_OF_DATE` execution.
- `backend/tests/test_phase4_regression.py` — Added 7 regression tests for `VALENGN` driver validation, missing `RESULT=` marker, `gnucobol` upfront `AS_OF_DATE` & `collect` path-traversal rejection, `INTEREST.RPT` `MAX_OUTPUT_BYTES` truncation, malformed oracle base64, COMP-3 15-digit `S9(13)V99` bounds/sign nibbles, semantic diff trailing-minus/multi-row mismatches, and C4 `DATEUTIL.cpy` copybook source retention.
- `reports/Phase4_Update_Bhuvan.md` — This Phase 4 completion report.

### Preserved Unrelated Local Modifications (Not Part of Phase 4 Submission)

The following pre-existing working-tree modifications were preserved untouched and unstaged:
- `backend/audit/__init__.py`
- `backend/stages/stage3_translate.py`
- `backend/tests/test_stage3_translate.py`
- `eval/ci_checks.py`
- Untracked local Python environment `.venv311/` (excluded from Phase 4 implementation files and commits)

## Contracts touched

No protected contract files were modified.

Verified via empty diff on `backend/core/contracts.py`, `backend/core/app.py`, `docker-compose.yml`, `samples/`, `frontend/`, and `.env.example`. Existing C1–C4 and C14–C16 Pydantic models and constants are imported directly from `backend/core/contracts.py`.

## Tests + real output

All Objective G verification commands below were executed fresh after Objectives A–F on branch `feat/bhuvan-phase4` (base `04ffcdd`, Windows PowerShell 5.1, `.\.venv311\Scripts\python.exe`):

1. **Focused Phase 4 tests (`exit code 0`):**
   ```powershell
   .\.venv311\Scripts\python.exe -m pytest backend\tests\test_stage2_tests.py backend\tests\test_sandbox_hardening.py backend\tests\test_phase4_integration.py backend\tests\test_phase4_regression.py -v
   ```
   Observed output: `29 passed in 5.60s` (`test_stage2_tests.py` 7/7, `test_sandbox_hardening.py` 6/6, `test_phase4_integration.py` 9/9, `test_phase4_regression.py` 7/7; 0 failed, 0 skipped).

2. **Full pytest suite (`exit code 0`):**
   ```powershell
   .\.venv311\Scripts\python.exe -m pytest -v
   ```
   Observed output: `129 passed in 13.84s` (0 failed, 0 skipped across `backend/audit/tests/`, `backend/tests/`, and `eval/tests/`).

3. **CI guardrail checks (`exit code 0`):**
   ```powershell
   .\.venv311\Scripts\python.exe eval\ci_checks.py
   ```
   Observed output:
   ```text
   [PASS] Banned-word policy check
   [PASS] Pinned samples SHA-256 check
   [PASS] Secret scan
   ```

4. **Phase 1 sandbox verifier (`exit code 0`):**
   ```powershell
   .\.venv311\Scripts\python.exe -m backend.sandboxes.verify_phase1_sandboxes
   ```
   Observed output:
   ```text
   PASS: AST/syntax check -> backend\sandboxes\gnucobol\runner.py
   PASS: AST/syntax check -> backend\sandboxes\java_jacoco\runner.py
   PASS: C1 timeout caps verified (compile=60s, run=15s, mutate=120s)
   PASS: VALENGN driver AS_OF_DATE determinism and -I include paths verified
   ```

5. **Diff hygiene (`exit code 0`):**
   ```powershell
   git diff --check
   ```
   Observed output: `diff_check_exit=0` (clean).

6. **Docker availability (`exit code 1`):**
   ```powershell
   docker info
   ```
   Observed output: `failed to connect to the docker API at npipe:////./pipe/dockerDesktopLinuxEngine; check if the path is correct and if the daemon is running: open //./pipe/dockerDesktopLinuxEngine: The system cannot find the file specified.`

*(Historical Objectives A–F note: Objective E also recorded a `25 passed in 2.98s` repeat determinism run across `test_phase4_integration.py`, `test_phase4_regression.py`, `test_clock_pinning.py`, and `test_fixture_split.py`, and Objective F confirmed zero additional integration defects without further edits.)*

## Known failures

- **Test & CI failures during Objective G:** None (`129 passed`, `29 passed` focused, CI 3/3 `[PASS]`, Phase 1 sandbox verifier 4/4 `PASS`).
- **Docker unavailability (environment limitation):** Docker Desktop daemon and native `cobc` are unavailable on this Windows host. Live five-service `docker compose --profile full up`, live `sandbox-cobol` compilation/execution of `VALENGN.cbl` and `INTCALC.cbl`, live `sandbox-java` container execution, and live container cgroup/network-isolation/read-only-rootfs enforcement were **not** executed locally and remain pending on a Docker-enabled host:
  ```powershell
  docker compose --profile full up -d --build
  curl.exe -s http://localhost:8001/health
  curl.exe -s http://localhost:8002/health
  .\.venv311\Scripts\python.exe -m pytest -v
  ```
  (Note: `backend/tests/test_phase4_integration.py` and `backend/tests/test_semantic_diff.py` did run real local JDK `javac`/`java` subprocess compilation/execution via `java_runner.app` `TestClient`, while GnuCOBOL execution in `cobol_runner.app` tests used `_run_subprocess` test doubles.)
- **`backend/core/app.py` orchestration limitation (ownership boundary):** Protected Manvil-owned `backend/core/app.py` currently invokes `validate_rules_against_cobol` only when `run.module == "VALENGN"`. Dual-module `INTCALC` Stage 2 validation is implemented and verified at `validate_rules_against_cobol` and the sandbox driver/runner layers, not through `POST /api/runs/{run_id}/execute`.

## Open CONTRACT QUESTIONs

None.

## Entry state for next phase

- **Branch & `HEAD`:** `feat/bhuvan-phase4` at `04ffcdd` (`04ffcdd75a18ebf9163e5e3a0a41e9a38cfb3316`), zero staged changes (`git diff --cached --stat` empty).
- **Phase 4 non-Docker verification status:** Passed (`129 passed` full pytest, `29 passed` focused Phase 4, CI 3/3 `[PASS]`, Phase 1 sandbox verifier 4/4 `PASS`, `git diff --check` clean, protected files unmodified).
- **Files remaining uncommitted for review:**
  - Tracked modified (Bhuvan Phase 4): `backend/sandboxes/gnucobol/runner.py`, `backend/sandboxes/gnucobol/valengn_driver.py`, `backend/sandboxes/java_jacoco/Dockerfile`, `backend/sandboxes/java_jacoco/runner.py`, `backend/sandboxes/rounding_oracle.py`, `backend/stages/stage2_tests.py`, `backend/tests/test_stage2_tests.py`
  - Untracked new (Bhuvan Phase 4): `backend/tests/test_sandbox_hardening.py`, `backend/tests/test_phase4_integration.py`, `backend/tests/test_phase4_regression.py`, `reports/Phase4_Update_Bhuvan.md`
  - Preserved unrelated local modifications (exclude from Phase 4 staging/commits): `backend/audit/__init__.py`, `backend/stages/stage3_translate.py`, `backend/tests/test_stage3_translate.py`, `eval/ci_checks.py`, `.venv311/`
- **Outstanding items before PR merge / next phase authorization:**
  1. Manvil's review and approval of Phase 4 changes and this report.
  2. Live Docker container verification on a Docker-enabled host (`docker compose --profile full up`, `/health`, live `VALENGN` & `INTCALC` container runs).
  3. Separate authorized named staging, commit, and push on `feat/bhuvan-phase4` (do not commit `.venv311/` or preserved unrelated edits).
  4. Manvil's decision/update in `backend/core/app.py` if `POST /api/runs/{run_id}/execute` should invoke Stage 2 for `INTCALC` as well as `VALENGN`.
  5. Next phase (e.g., Stage 4 Pagila if approved) is **not** authorized until Stage 1–3 benchmarks and Manvil's explicit sign-off are complete.
