# Phase 2 Update — Bhuvan (Sandboxes & Verification)

## Commit SHA
- Branch: `feat/bhuvan-phase2` (original base `0359043`, reconciled with `main` at `8cc2f33` which includes `fd840df`)
- Phase 2 implementation commit: `94445fd` (`feat(phase2): add copybook parser, semantic diff, stage 2 validation, and VALENGN fixtures`)
- Initial Phase 2 report commit: `f653a2b` (`docs(phase2): add Bhuvan Phase 2 completion report`)
- Merge commit from `main`: `277663d` (`Merge branch 'main' into feat/bhuvan-phase2`, integrating `0359043..8cc2f33` with zero conflicts)
- Report update commit: committed on `feat/bhuvan-phase2` immediately after `277663d`
- Feature branch push status: Pushed to `origin/feat/bhuvan-phase2` (not merged to `main`; PR to `main` still needs to be opened)

## Files changed
### Created in Phase 2 (`feat/bhuvan-phase2`)
- `backend/sandboxes/copybook_parser.py` — COBOL copybook parser supporting `ACCTREC.cpy`, `TXNREC.cpy`, `DATEUTIL.cpy`, and `ERRCODES.cpy`, including `PIC` declarations, signed fields (`S`), implied decimal points (`V`), `COMP-3` packed decimals, `COMP` binary sizes, `REDEFINES`, `OCCURS`, `88`-level condition names, and strict `Decimal`/string arithmetic (rejecting binary `float` values).
- `backend/sandboxes/semantic_diff.py` — Copybook-aware C3 semantic diff comparing COBOL and candidate Java outputs across `linkage`, `stdout`, and `INTEREST.RPT`, classifying differences into `rounding`, `truncation`, `sign`, `date`, `whitespace`, and `other`, returning `ParityResult` and `FieldDiff` models.
- `backend/stages/stage2_tests.py` — Stage 2 rule validation runner targeting unmodified `VALENGN.cbl` via `backend/sandboxes/gnucobol/valengn_driver.py` and canonical C2 `case.json` fixtures, accepting/generating Stage 1 `ExtractedRule` predictions, comparing `linkage` (`LS-RESULT-CODE`, `LS-ERROR-CODE`, `LS-ERROR-MESSAGE`) and `stdout` (`FULL` path), computing Rule-Validation Pass Rate, flagging every mismatch individually, and computing COBOL statement and paragraph coverage from GnuCOBOL `-ftrace` (without reporting branch coverage).
- `fixtures/VALENGN/VALENGN-0001/case.json` through `fixtures/VALENGN/VALENGN-0009/case.json` — Nine canonical C2 fixtures covering `VDAT`, `VACT`, `VAMT`, `LUHN`, and `FULL` across `repair` and `heldout` splits.
- `backend/tests/test_copybook_parser.py` — Focused tests for `PIC` parsing, all four supported copybooks, `COMP-3` roundtrip, `DISPLAY` overpunch signs, record decoding, and float rejection.
- `backend/tests/test_semantic_diff.py` — Focused tests including the `10.50` vs `10.49` (`0.01` seeded discrepancy -> `mismatch` + `rounding`) regression test across scalar, `INTEREST.RPT` report row, structured records, and live `java_jacoco` runner execution, plus all six `DiffKind` categories, `linkage`, and `stdout`.
- `backend/tests/test_stage2_tests.py` — Focused tests for canonical fixture loading, Stage 2 pass rate, individual mismatch flags, `FULL` path `stdout` + `linkage` comparison, GnuCOBOL `-ftrace` statement/paragraph coverage (asserting no branch coverage), and HTTP `TestClient` integration with `backend/sandboxes/gnucobol/runner.py`.
- `reports/Phase2_Update_Bhuvan.md` — This Phase 2 completion report.

### Preserved Unchanged (Not Staged or Committed)
- Protected Manvil-owned files untouched: `backend/core/contracts.py`, `docker-compose.yml`, `backend/core/app.py`.
- Pinned upstream samples untouched: `samples/cobol-banking-masterclass/` (all SHA-256 checks pass).
- Pre-existing local uncommitted edits preserved untouched outside Phase 2 commits: `backend/audit/__init__.py`, `backend/stages/stage3_translate.py`, `backend/tests/test_stage3_translate.py`, `eval/ci_checks.py`, and untracked `.venv311/`.

## Contracts touched
- `backend/core/contracts.py` was **imported only, not modified**.
- Imported models used directly:
  - C1: `SandboxRunRequest`, `SandboxRunResponse`, `SandboxKind`, `SandboxStatus`
  - C2: `CanonicalFixture`
  - C3: `OutputChannel`, `ParityVerdict`, `DiffKind`, `SourceLocation`, `FieldDiff`, `ParityResult`
  - C4: `TraceEvent`
  - C5: `TEST_ID_REGEX`
  - Stage 1 / FinOps: `ExtractedRule`, `TokenLedgerEntry`

## Tests + real output

### Implemented Functionality & Test Coverage Summary
- **Copybook Parser (`test_copybook_parser.py`):** 4 tests passing covering `parse_pic`, all 4 standard copybooks (`ACCTREC.cpy`, `TXNREC.cpy`, `DATEUTIL.cpy`, `ERRCODES.cpy`), `COMP-3` pack/unpack, `DISPLAY` overpunch signs, `REDEFINES`/`OCCURS`, record decoding, and `TypeError` on `float`.
- **Semantic Diff (`test_semantic_diff.py`):** 5 tests passing covering the `10.50` vs `10.49` (`0.01` seeded discrepancy -> `ParityVerdict.MISMATCH`, `DiffKind.ROUNDING`) regression across `INTEREST.RPT` text/report/records and real `javac`/`java` execution via `backend/sandboxes/java_jacoco/runner.py`, all 6 `DiffKind` values, `linkage`, and `stdout`.
- **Stage 2 Rule Validation (`test_stage2_tests.py`):** 4 tests passing covering C2 fixture loading (`VALENGN-0001`..`VALENGN-0009`), Stage 1 `ExtractedRule` predictions, Rule-Validation Pass Rate (`7/9 = 0.7778` with 2 seeded prediction mismatches producing 4 individual field flags), `FULL` path `stdout` + `linkage` comparison, GnuCOBOL `-ftrace` statement & paragraph coverage (`7/7` paragraphs = `1.0`, zero branch coverage), and `SandboxClient` -> `gnucobol/runner.py` HTTP `POST /run` contract integration.
- **Full Repository Suite & CI Guardrails:** All 64 tests (including existing Stage 3 tests in `backend/tests/test_stage3_translate.py` and updated `main` tests from `fd840df`..`8cc2f33`) and all `eval/ci_checks.py` and `verify_phase1_sandboxes.py` checks pass.

### Actual Commands Executed & Output
1. `.\.venv311\Scripts\python.exe -m pytest -v` (exit code `0`):
```text
64 passed in 6.96s
```
   Included:
   - `backend/tests/test_copybook_parser.py`: 4 passed
   - `backend/tests/test_semantic_diff.py`: 5 passed
   - `backend/tests/test_stage2_tests.py`: 4 passed
   - `backend/tests/test_stage3_translate.py`: 6 passed
   - Remaining backend, audit, contract, API, prompt guard, repair loop, INTCALC, baseline, adjudication, and CI tests: 45 passed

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
- **Docker daemon / `cobc` unavailable on Windows host:** `docker ps` failed to connect to `npipe:////./pipe/dockerDesktopLinuxEngine` (`Docker Desktop.exe` is not present on this host, and `cobc` is not installed locally). As a result:
  - Live Docker container builds (`sandbox-cobol` / `sandbox-java`) were not executed in this environment.
  - COBOL execution in Stage 2 tests used deterministic simulation and mocked `subprocess.run` behind the real `gnucobol/runner.py` FastAPI HTTP endpoint, while Java execution (`10.49` vs `10.50` rounding regression) executed real `javac.exe` + `java.exe` through `java_jacoco/runner.py`.
- **Pre-existing local uncommitted changes:** Unrelated modifications in `backend/audit/__init__.py`, `backend/stages/stage3_translate.py`, `backend/tests/test_stage3_translate.py`, and `eval/ci_checks.py` were intentionally left uncommitted in the working tree as instructed.

## Open CONTRACT QUESTIONs
None

## Entry state for next phase
- `feat/bhuvan-phase2` implements the Phase 2 copybook parser, C3 semantic field diff, Stage 2 rule validation for `VALENGN.cbl`, and canonical `fixtures/VALENGN/*/case.json` fixtures, reconciled onto latest `main` (`8cc2f33` / `fd840df`) and verified by 64 passing pytest cases and passing CI checks.
- Remaining limitations before Phase 3: run live `docker compose --profile full up --build` verification on a host with Docker Desktop running to exercise live `cobc` `-ftrace` output end-to-end against `sandbox-cobol`.
- Next phase (Phase 3 on `feat/bhuvan-phase3` from updated `main`): implement deterministic Repair vs. Held-Out split (`fixtures/<MODULE>/split.json`) + `PIC` boundary generator, `INTCALC` `ACCTMAST.DAT` loader harness + `.xx5` empirical rounding check, and C4 runtime `trace.jsonl` -> `file:line` mapper.
