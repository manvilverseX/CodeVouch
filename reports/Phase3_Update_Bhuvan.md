# Phase 3 Update — Bhuvan (Sandboxes & Verification)

## Commit SHA
- Branch: `feat/bhuvan-phase3` (branched from updated `origin/main` at `0bf2dd4`)
- Phase 3 implementation commit: `8777ac0` (`feat(phase3): add INTCALC loader, R3 clock pinning, R4 rounding oracle, C15 split guard, and C4 trace mapper`)
- Report commit: committed on `feat/bhuvan-phase3` immediately after `8777ac0`
- Feature branch push status: Pushed to `origin/feat/bhuvan-phase3` (not merged to `main`; PR to `main` still needs to be opened)

## Files changed
### Created in Phase 3 (`feat/bhuvan-phase3`)
- `backend/sandboxes/clock_pinning.py` — R3 `AS_OF_DATE` calendar validation (`YYYYMMDD`), `COB_CURRENT_DATE` (`YYYY/MM/DD 00:00:00`) formatting, and `resolve_cobol_clock_env` overriding host clock/env when pinned while preserving default behavior when omitted.
- `backend/sandboxes/gnucobol/intcalc_driver.py` — Thin COBOL loader (`INTCALC_LOADER.cbl` / `INTCALCLDR`) and C2 validator reading `ACCTREC.cpy` to build indexed `ACCTMAST.DAT` (`RECORD KEY IS ACCT-NUMBER`), validate widths/keys/Decimal precision (rejecting floats), encode `COMP-3` packed decimals (`encode_acctrec_binary`) and `SIGN IS LEADING SEPARATE` fixed-width loader records, flatten `INTCALC.cbl` + `ACCTREC.cpy` + `DATEUTIL.cpy` with `-I` include flags (no `Makefile`), and pin `AS_OF_DATE`.
- `backend/sandboxes/rounding_oracle.py` — R4 empirical `.xx5` rounding verification harness (`INTCALC-R4-001`..`003`: `100.00`/`300.00`/`500.00` × `0.018000` × `1` / `360` = `0.005`, `0.015`, `0.025`) using `Decimal` arithmetic (`ROUND_HALF_UP`, `ROUND_HALF_EVEN`, `ROUND_DOWN`), reporting inconsistencies instead of forcing a single rule.
- `backend/sandboxes/fixture_split.py` — C15 deterministic SHA-256 Repair vs. Held-Out split (`SplitManifest` with `integrity_sha256`), `PIC` boundary fixture generator (`0.00`, negative, large balance, `Feb 29`, month-ends, day `31` under `30/360`, `.xx5` boundary), fail-closed `enforce_repair_split_guard` (blocking held-out, spoofed, unregistered, missing, malformed, duplicate, or tampered manifests), and `assert_no_heldout_prompt_leakage`.
- `backend/sandboxes/trace_mapper.py` — C4 GnuCOBOL `-ftrace` normalizer producing `trace.jsonl` (`NormalizedTraceRecord` preserving `raw` lines without fabricating line numbers), static COBOL write-site indexer (`index_cobol_writes`), and reverse-order last-write mapper (`map_divergent_field_to_source`, `annotate_parity_diffs_with_trace`) distinguishing `direct`, `inferred`, and `unresolved` attributions (tracing `INT-AMT` via `WS-RD-INT` `592` to `INTCALC.cbl:571`).
- `fixtures/VALENGN/split.json` — Frozen C15 split manifest matching existing `VALENGN-0001`..`0009` fixtures.
- `fixtures/INTCALC/INTCALC-0001/case.json` through `INTCALC-0010/case.json` and `fixtures/INTCALC/split.json` — Ten canonical C2 `INTCALC` boundary fixtures and frozen deterministic C15 split (`7` repair, `3` held-out).
- `backend/tests/test_clock_pinning.py`, `backend/tests/test_intcalc_driver.py`, `backend/tests/test_rounding_oracle.py`, `backend/tests/test_fixture_split.py`, `backend/tests/test_trace_mapper.py`, `backend/tests/test_phase3_integration.py` — Focused Phase 3 unit and end-to-end integration tests.
- `reports/Phase3_Update_Bhuvan.md` — This Phase 3 completion report.

### Modified in Phase 3 (`feat/bhuvan-phase3`)
- `backend/sandboxes/gnucobol/runner.py` — Validates non-empty `AS_OF_DATE` via `validate_as_of_date` (HTTP 400 on invalid calendar dates) while preserving behavior when omitted.
- `backend/sandboxes/gnucobol/Dockerfile` — Copies `backend/sandboxes/clock_pinning.py` alongside `runner.py` and `contracts.py`.

### Preserved Unchanged
- Manvil-owned protected files untouched: `backend/core/contracts.py`, `docker-compose.yml`, `backend/core/app.py`.
- Pinned upstream samples untouched: `samples/cobol-banking-masterclass/` (CI SHA-256 checks pass).
- Unrelated local uncommitted edits preserved unstaged outside `feat/bhuvan-phase3`: `backend/audit/__init__.py`, `backend/stages/stage3_translate.py`, `backend/tests/test_stage3_translate.py`, `eval/ci_checks.py`, and `.venv311/`.

## Contracts touched
- `backend/core/contracts.py` was **imported only, not modified**.
- Imported models and constants used directly:
  - C1: `SandboxKind`, `SandboxRunRequest`, `SandboxRunResponse`, `SandboxStatus`, `SANDBOX_TIMEOUT_COMPILE_S`, `SANDBOX_TIMEOUT_RUN_S`
  - C2: `CanonicalFixture`, `FixtureOrigin`, `FixtureSplit`
  - C3: `DiffKind`, `FieldDiff`, `OutputChannel`, `ParityResult`, `ParityVerdict`, `SourceLocation`
  - C4: `TraceEvent`
  - Base model: `ContractModel`

## Tests + real output

### Verification Summary by Deliverable
- **Loader & COMP-3 (`test_intcalc_driver.py`):** 4 passed — single and multi-account `case.json` validation, positive (`12345.67`), negative (`-250.50`), zero (`0.00`), 6-decimal rates (`0.048500`), `ACCTREC.cpy` binary `COMP-3` round-trip decode, rejection of missing fields/duplicate keys/overflow widths/excess precision/floats, and `gnucobol/runner.py` HTTP `/run` integration with mocked `subprocess.run`.
- **R3 Clock Pinning (`test_clock_pinning.py`):** 4 passed — valid/invalid `YYYYMMDD` rejection (`20260230`, `20230229`, etc.), host clock/`COB_CURRENT_DATE` isolation, distinct pinned dates, and omitted-override preservation.
- **R4 Empirical `.xx5` Rounding (`test_rounding_oracle.py`):** 3 passed — exact `Decimal` boundary calculation (`0.005`, `0.015`, `0.025`), half-away-from-zero (`0.01`, `0.02`, `0.03`) confirming `INTCALC.cbl:355-357` comment contradiction, separation from `bankers_half_even` and `truncation_down`, and `INCONSISTENT` reporting when cases disagree. Combined with committed live `sandbox-cobol` GnuCOBOL 3.1.2 evidence in `reports/runs/mutation-intcalc-001.jsonl` & `reports/Phase3_Update_Suhas.md` (`100.00 * 0.018 * 1 / 360 = 0.01`, killing `M-002.patch` `MODE IS NEAREST-EVEN` on `INTCALC-MUT-003`).
- **C15 Split & Guard (`test_fixture_split.py`):** 5 passed — deterministic `VALENGN` & `INTCALC` `split.json` manifests, zero overlap, complete coverage, fail-closed rejection of held-out/spoofed/unregistered/missing/malformed/duplicate/tampered manifests, and prompt leakage guard.
- **C4 Trace Mapper & E2E (`test_trace_mapper.py`, `test_phase3_integration.py`):** 5 passed — `trace.jsonl` ordering, malformed line handling, no invented line numbers when metadata is missing, last-write reverse scan across `303..382 -> 571 -> 592` and `571 -> 577`, `direct` vs `inferred` vs `unresolved`, and end-to-end mapping of `INT-AMT` rounding mismatch to `INTCALC.cbl:571`.

### Actual Commands Executed & Output
1. `.\.venv311\Scripts\python.exe -m pytest -v` (exit code `0`):
```text
102 passed in 12.39s
```
   Included all Phase 1, Phase 2 (`test_copybook_parser.py` 4/4, `test_semantic_diff.py` 5/5, `test_stage2_tests.py` 4/4), Phase 3 (`test_clock_pinning.py` 4/4, `test_intcalc_driver.py` 4/4, `test_rounding_oracle.py` 3/3, `test_fixture_split.py` 5/5, `test_trace_mapper.py` 4/4, `test_phase3_integration.py` 1/1), Stage 1/3, audit/faults, and Suhas's `eval/` tests.
2. `.\.venv311\Scripts\python.exe eval\ci_checks.py` (exit code `0`):
```text
[PASS] Banned-word policy check
[PASS] Pinned samples SHA-256 check
[PASS] Secret scan
```
3. `.\.venv311\Scripts\python.exe -m backend.sandboxes.verify_phase1_sandboxes` (exit code `0`):
```text
PASS: AST/syntax check -> backend\sandboxes\gnucobol\runner.py
PASS: AST/syntax check -> backend\sandboxes\java_jacoco\runner.py
PASS: C1 timeout caps verified (compile=60s, run=15s, mutate=120s)
PASS: VALENGN driver AS_OF_DATE determinism and -I include paths verified
```

## Known failures
- **Docker Desktop daemon unavailable on this Windows host:** `docker desktop start` exited without bringing up the daemon (`failed to connect to the docker API at npipe:////./pipe/dockerDesktopLinuxEngine`, WSL1 unsupported / WSL2 Linux engine not active in this session), and `cobc` is not installed natively on Windows. Consequently:
  - Live `sandbox-cobol` container execution of `INTCALC_LOADER.cbl` + `INTCALC.cbl` could not be executed locally in this session.
  - All runner HTTP contract tests (`test_intcalc_driver.py`, `test_stage2_tests.py`, `test_rounding_oracle.py`, `test_phase3_integration.py`) verified request construction, `gnucobol/runner.py` `/run` handling, `AS_OF_DATE` / `COB_CURRENT_DATE` injection, and output/trace parsing against simulated `cobc` subprocess outputs, while empirical GnuCOBOL 3.1.2 `.xx5` behavior (`0.005 -> 0.01`) is corroborated by committed repo evidence in `reports/runs/mutation-intcalc-001.jsonl` (`M-002` killed by `INTCALC-MUT-003`).
- **Pre-existing uncommitted local files:** `backend/audit/__init__.py`, `backend/stages/stage3_translate.py`, `backend/tests/test_stage3_translate.py`, `eval/ci_checks.py`, and `.venv311/` remain unstaged in the working tree.

## Open CONTRACT QUESTIONs
None

## Entry state for next phase
- `feat/bhuvan-phase3` is pushed at `origin/feat/bhuvan-phase3` with all Phase 3 deliverables and 102 passing tests.
- Remaining verification before Phase 4 freeze: run live `sandbox-cobol` Docker verification on a Docker-enabled host to execute `INTCALC_LOADER.cbl` + `INTCALC.cbl` end-to-end and inspect raw GnuCOBOL `-ftrace` / `-ftraceall` output on `INTCALC-0001`..`0010`.
- Next phase (`feat/bhuvan-phase4` from updated `main`): fresh-clone Docker integration verification with Manvil and Suhas (plus conditional `postgres_pagila` stretch only after Stages 1–3 benchmarks are green).
