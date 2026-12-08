# Phase 1 Update — Bhuvan (Sandboxes & Verification)

## Commit SHA
- Branch: `feat/bhuvan-phase1` (synced with `origin/main` at `e606919`)
- Latest Phase 1 commit: `58546a3` (`feat(sandbox): add VALENGN driver and Phase 1 sandbox checks`)
- Prior Phase 1 commits on `feat/bhuvan-phase1`:
  - `01145c9` (`feat(sandbox): add java_jacoco C1 runner and container setup`)
  - `8e56c01` (`feat(sandbox): add gnucobol C1 runner and container setup`)

## Files changed
- `backend/sandboxes/gnucobol/Dockerfile` — Debian Bookworm + GnuCOBOL + Python 3 venv container image running as non-root `sandbox` user on port `9001`, copying `backend/core/contracts.py` and `backend/sandboxes/gnucobol/runner.py` from repo-root build context.
- `backend/sandboxes/gnucobol/runner.py` — FastAPI server (`GET /health`, `POST /run`) decoding base64 `workdir_files` into `/tmp`, enforcing C1 timeouts, compiling directly with `cobc` (`-I` include paths, `-ftrace`, no `Makefile`), forwarding `env` / `AS_OF_DATE` (`COB_CURRENT_DATE`), and returning base64 `SandboxRunResponse`.
- `backend/sandboxes/gnucobol/valengn_driver.py` — Thin Python driver helper validating `VALENGN` `CanonicalFixture` payloads and assembling deterministic `SandboxRunRequest` compile/run payloads with unmodified `VALENGN.cbl` + `ERRCODES.cpy` and `AS_OF_DATE`.
- `backend/sandboxes/java_jacoco/Dockerfile` — Debian Bookworm + OpenJDK 17 + Python venv image downloading JUnit Console (`1.11.4`), JaCoCo (`0.8.12`), and PIT CLI (`1.17.1` + `pitest-junit5-plugin` `1.2.1` + transitive jars) at build time with SHA-256 verification (no `.jar` files committed), running as non-root `sandbox` user on port `9002`.
- `backend/sandboxes/java_jacoco/runner.py` — FastAPI server (`GET /health`, `POST /run`) supporting offline `compile` (`javac`), `run` (`java` / JUnit Console + optional JaCoCo coverage), and `mutate` (PITest CLI `MutationCoverageReport`) with C1 timeout enforcement and `AS_OF_DATE` forwarding.
- `backend/sandboxes/verify_phase1_sandboxes.py` — Static AST/syntax checks on both runners, C1 timeout cap checks, and `valengn_driver.py` clock-determinism / `-I` include-path checks.
- `reports/Phase1_Update_Bhuvan.md` — Phase 1 handoff report.
- Protected files left untouched: `backend/core/contracts.py`, `docker-compose.yml`, `samples/`, and `fixtures/`.

## Contracts touched
- `backend/core/contracts.py` was **imported only, not edited**.
- **C1 (`SandboxRunRequest`, `SandboxRunResponse`, `SandboxKind`, `SandboxStatus`, `SANDBOX_TIMEOUTS_S`):** Imported directly in both `backend/sandboxes/gnucobol/runner.py` and `backend/sandboxes/java_jacoco/runner.py`, enforcing `compile=60s`, `run=15s`, and `mutate=120s`.
- **C2 (`CanonicalFixture`):** Imported directly in `backend/sandboxes/gnucobol/valengn_driver.py` to validate `VALENGN` inputs and extract `as_of_date` into `AS_OF_DATE`.

## Tests + real output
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

## Known failures
- **Docker not run locally on Windows:** `docker` / Docker Desktop is not installed on the local Windows workstation, so `docker build`, `docker compose --profile full up`, live `sandbox-cobol` (`:9001`) and `sandbox-java` (`:9002`) container execution, `VALENGN.cbl` compilation/execution inside GnuCOBOL, empirical `AS_OF_DATE` / `COB_CURRENT_DATE` verification in the container, and offline JUnit/JaCoCo/PITest container runs are unverified locally.
- **`fastapi` not installed in local Windows Python (`3.14.3`):** Live FastAPI HTTP `POST /run` and `GET /health` tests and the optional runtime `_effective_timeout_s` check inside `backend/sandboxes/verify_phase1_sandboxes.py` did not execute locally (covered via AST/syntax verification and `contracts.py` Pydantic checks instead).

## Open CONTRACT QUESTIONs
None

## Entry state for next phase
- Phase 1 sandbox Dockerfiles, FastAPI `C1` runners (`:9001`, `:9002`), `VALENGN` `C2` driver helper, and static/determinism verification script are committed on `feat/bhuvan-phase1` (with `reports/Phase1_Update_Bhuvan.md` ready to commit).
- Before merging `feat/bhuvan-phase1` into `main` (or as the first step in a Docker-capable environment), build and smoke-test both containers (`docker compose --profile full up --build`), verify `POST /run` on `VALENGN` with two different system clocks and identical `as_of_date`, and verify offline Java `compile` / `run` / `mutate`.
- After `feat/bhuvan-phase1` is verified and merged into `main`, cut `feat/bhuvan-phase2` from updated `main` to build the copybook parser, `stage2_tests.py`, and `C3` semantic diff.
