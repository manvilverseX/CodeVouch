# Phase 1 Update — Bhuvan (Sandboxes & Verification)

## Commit SHA
- Branch: `feat/bhuvan-phase1` (merged with `origin/main` at `236b773` via `ae0e949`)
- Latest code commit on `feat/bhuvan-phase1`: `dc3da31` (`fix(gnucobol): use executable work tmpfs`)
- Prior Phase 1 commits on `feat/bhuvan-phase1`:
  - `ae0e949` (`Merge remote-tracking branch 'origin/main' into feat/bhuvan-phase1`)
  - `00aaa00` (`docs(phase1): add Bhuvan Phase 1 handoff report`)
  - `58546a3` (`feat(sandbox): add VALENGN driver and Phase 1 sandbox checks`)
  - `01145c9` (`feat(sandbox): add java_jacoco C1 runner and container setup`)
  - `8e56c01` (`feat(sandbox): add gnucobol C1 runner and container setup`)

## Files changed
- `backend/sandboxes/gnucobol/Dockerfile` — Debian Bookworm + GnuCOBOL + Python 3 venv container image running as non-root `sandbox` user on port `9001`, copying `backend/core/contracts.py` and `backend/sandboxes/gnucobol/runner.py` from repo-root build context.
- `backend/sandboxes/gnucobol/runner.py` — FastAPI server (`GET /health`, `POST /run`) decoding base64 `workdir_files` into an isolated temp directory via `_tmp_base_dir()` (preferring `/work`, falling back to `/tmp` then `tempfile.gettempdir()`), enforcing C1 timeouts, compiling directly with `cobc` (`-I` include paths, `-ftrace`, no `Makefile`), forwarding `env` / `AS_OF_DATE` (`COB_CURRENT_DATE`), and returning base64 `SandboxRunResponse`.
- `backend/sandboxes/gnucobol/valengn_driver.py` — Thin Python driver helper validating `VALENGN` `CanonicalFixture` payloads and assembling deterministic `SandboxRunRequest` compile/run payloads with unmodified `VALENGN.cbl` + `ERRCODES.cpy` and `AS_OF_DATE`.
- `backend/sandboxes/java_jacoco/Dockerfile` — Debian Bookworm + OpenJDK 17 + Python venv image downloading JUnit Console (`1.11.4`), JaCoCo (`0.8.12`), and PIT CLI (`1.17.1` + `pitest-junit5-plugin` `1.2.1` + transitive jars) at build time with SHA-256 verification (no `.jar` files committed), running as non-root `sandbox` user on port `9002`.
- `backend/sandboxes/java_jacoco/runner.py` — FastAPI server (`GET /health`, `POST /run`) supporting offline `compile` (`javac`), `run` (`java` / JUnit Console + optional JaCoCo coverage), and `mutate` (PITest CLI `MutationCoverageReport`) with C1 timeout enforcement and `AS_OF_DATE` forwarding.
- `backend/sandboxes/verify_phase1_sandboxes.py` — Static AST/syntax checks on both runners, C1 timeout cap checks, and `valengn_driver.py` clock-determinism / `-I` include-path checks.
- `reports/Phase1_Update_Bhuvan.md` — Phase 1 handoff report (updated with container verification results).
- Shared/protected files not modified by Bhuvan: `backend/core/contracts.py`, `docker-compose.yml` (Manvil's `main` updates merged cleanly via `ae0e949`), `samples/`, and `fixtures/`.

## Contracts touched
- `backend/core/contracts.py` was **imported only, not edited**.
- **C1 (`SandboxRunRequest`, `SandboxRunResponse`, `SandboxKind`, `SandboxStatus`, `SANDBOX_TIMEOUTS_S`):** Imported directly in both `backend/sandboxes/gnucobol/runner.py` and `backend/sandboxes/java_jacoco/runner.py`, enforcing `compile=60s`, `run=15s`, and `mutate=120s`.
- **C2 (`CanonicalFixture`):** Imported directly in `backend/sandboxes/gnucobol/valengn_driver.py` to validate `VALENGN` inputs and extract `as_of_date` into `AS_OF_DATE`.

## Tests + real output

### 1. Local Static & CI Checks
- `python -m backend.sandboxes.verify_phase1_sandboxes` (exit code `0`):
```text
PASS: AST/syntax check -> backend\sandboxes\gnucobol\runner.py
PASS: AST/syntax check -> backend\sandboxes\java_jacoco\runner.py
PASS: C1 timeout caps verified (compile=60s, run=15s, mutate=120s)
PASS: VALENGN driver AS_OF_DATE determinism and -I include paths verified
```
- `python eval/ci_checks.py` (exit code `0`):
```text
[PASS] Banned-word policy check
[PASS] Pinned samples SHA-256 check
[PASS] Secret scan
```

### 2. Live GnuCOBOL Container Verification (`codevouch-sandbox-cobol-1`, rebuilt after `dc3da31`)
- **`/work` executable tmpfs mount & probe** (`docker exec`, exit code `0`):
  - `/proc/mounts`: `tmpfs /work tmpfs rw,nosuid,nodev,relatime,size=65536k 0 0`
  - `ls -ld /work`: `drwxrwxrwt 2 root root 40 Dec  9 09:42 /work`
  - Probe output: `WORK_EXEC_OK`, `PROBE_EXIT_CODE=0`
- **Health check (`GET http://127.0.0.1:9001/health` inside container, exit code `0`):**
  - HTTP `200`: `{"status":"ok","service":"sandbox-cobol","cobc_available":true}`
- **Temporary in-memory COBOL smoke test (not committed to repo; `SMOKE.cbl` sent in `workdir_files`):**
  - Compile (`POST /run`, `job_id="cobol-smoke-compile-1"`, `kind="compile"`, `timeout_s=60`): HTTP `200`, `status="ok"`, `exit_code=0`, `duration_ms=208`, `stderr=""`
  - Run (`POST /run`, `job_id="cobol-smoke-run-1"`, `kind="run"`, `timeout_s=15`): HTTP `200`, `status="ok"`, `exit_code=0`, `duration_ms=177`, decoded `stdout='COBOL_SMOKE_OK\n'`, `stderr=""`
- **Live HTTP `VALENGN` canonical `case.json` execution (`POST http://127.0.0.1:9001/run` inside container, exit code `0`):**
  - Fixture values from `backend/core/app.py:108-123` (`VALENGN-0001`, `as_of_date="20260329"`, `function_code="VDAT"`, `input_data="20240229".ljust(80)`), processed via `load_valengn_case()` and `build_valengn_run_request()` (`env={"AS_OF_DATE":"20260329"}`, `timeout_s=15`, `collect=["stdout","stderr","trace"]`).
  - HTTP `200`: `status="ok"`, `exit_code=0`, `duration_ms=260`, `truncated=false`
  - Decoded `stdout`:
```text
RESULT=Y
ERROR_CODE= (4 trailing spaces)
ERROR_MESSAGE= (80 trailing spaces)
AS_OF_DATE=20260329
```
  - Decoded `stderr`: *(empty)*
  - Decoded `trace`: confirmed execution in `/work/cv_gnucobol_kdayyyiv/` across `VALENGN_DRIVER.cbl` and `samples/cobol-banking-masterclass/VALENGN.cbl` (`0000-MAIN-DISPATCH` -> `2000-VALIDATE-DATE`).

### 3. Live Java Container Verification (`codevouch-sandbox-java-1`)
- **Health check (`GET http://127.0.0.1:9002/health` inside container, exit code `0`):**
  - HTTP `200`: `{"status":"ok","service":"sandbox-java","javac_available":true,"java_available":true,"junit_jar_present":true,"jacoco_agent_present":true,"pit_jars_present":true}`
- **Temporary in-memory Java smoke test (`Smoke.java` sent in `workdir_files`):**
  - Compile (`POST /run`, `job_id="java-smoke-compile-1"`, `kind="compile"`, `timeout_s=60`): HTTP `200`, `status="ok"`, `exit_code=0`, `duration_ms=1000`, `outputs={"stdout":"","stderr":""}`
  - Run (`POST /run`, `job_id="java-smoke-run-1"`, `kind="run"`, `timeout_s=15`): HTTP `200`, `status="ok"`, `exit_code=0`, `duration_ms=677`, decoded `stdout='JAVA_SMOKE_OK\n'`, `stderr=""`

### 4. `AS_OF_DATE` Determinism Verification (Direct `post_run()` Invocations — Not HTTP Requests)
- Because PID 1's environment inside `codevouch-sandbox-cobol-1` is fixed at container startup, two separate short-lived Python processes (`docker exec -e COB_CURRENT_DATE=... python3`) directly called `asyncio.run(post_run(req))` on the identical `VALENGN-0001` request payload (`env={"AS_OF_DATE": "20260329"}`, no request-level `COB_CURRENT_DATE`), without altering PID 1 or the container OS clock:
  - **Run A** (inherited `COB_CURRENT_DATE=2026/12/09 12:00:00`, exit `0`): `status="ok"`, `exit_code=0`, `duration_ms=294`, `RESULT=Y`, blank `ERROR_CODE`/`ERROR_MESSAGE`, `AS_OF_DATE=20260329`, `stderr=""`
  - **Run B** (inherited `COB_CURRENT_DATE=2031/11/05 14:30:00`, exit `0`): `status="ok"`, `exit_code=0`, `duration_ms=191`, `RESULT=Y`, blank `ERROR_CODE`/`ERROR_MESSAGE`, `AS_OF_DATE=20260329`, `stderr=""`
- **Comparison** (excluding `duration_ms`, `job_id`, and random `/work/cv_gnucobol_<random>/` paths in raw `trace`):
  - `status`, `exit_code`, `truncated`, decoded `stdout`, decoded `stderr`, and normalized `trace` all matched (`ALL_DETERMINISTIC_FIELDS_MATCH=True`).

## Known failures
- **Internal Docker network isolation (`sandbox-net` `internal: true`):** Host requests to `http://localhost:9002/health` failed with connection refused (`WinError 10061`) because sandbox ports are not published to the Windows host; container checks ran via `127.0.0.1` inside each container. End-to-end `backend` -> `sandbox-cobol` / `sandbox-java` networking over `sandbox-net` has not yet been tested alongside `db` and `backend`.
- **`codevouch-sandbox-java-1` image age & extended modes:** `codevouch-sandbox-java-1` was created prior to PR #3's merge (`2026-12-08T19:00:31Z`); `compile` and `run` smoke tests passed, while `mutate` (PITest CLI) and JaCoCo XML report generation were not executed in this Phase 1 smoke pass.
- **Host Windows Python (`3.14.3`):** `.venv` and `fastapi` are not installed on the Windows host, so importing `backend.core.app` on the host raises `ModuleNotFoundError: No module named 'fastapi'` and `verify_phase1_sandboxes.py` skips its optional runtime `fastapi` branch locally.
- **Physical `fixtures/` directory:** No `fixtures/VALENGN/.../case.json` file exists on disk yet (the live `VALENGN` run used the `app.py` default fixture values).

## Open CONTRACT QUESTIONs
None

## Entry state for next phase
- `reports/Phase1_Update_Bhuvan.md` is updated with local and live container verification outputs and is awaiting final review before committing, pushing `feat/bhuvan-phase1`, and opening a PR to `main`.
- After `feat/bhuvan-phase1` is reviewed and merged into `main`, cut `feat/bhuvan-phase2` from updated `main` to build the copybook parser, `stage2_tests.py`, and `C3` semantic diff.
