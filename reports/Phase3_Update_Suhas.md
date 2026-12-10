# Phase 3 Update: Suhas (Mutation Testing and Benchmark Replay)

## Commit SHA
- **Branch:** `feat/suhas-phase3`, cut from `main` @ `fd840df`.
- **Code commit:** `3bae5c5`. The mutation result and this report are in the commit after it.

## Files changed
New:
- `eval/mutation.py`: runs COBOL mutants on temporary copies, computes the kill rate, and can run PIT on a translated Java file (`--java`).
- `eval/mutants/INTCALC/M-001..M-018.patch` and `cases.json` (3 mutation cases).
- `eval/intcalc_driver.cbl`: stand-in loader that builds `ACCTMAST.DAT` and calls `INTCALC`.
- `eval/run_benchmark.py`: `--replay` (reads `reports/runs/*.jsonl` only) and `--live` (runs B0/B1).
- `eval/tests/test_mutation.py`, `eval/tests/test_run_benchmark.py`.
- `reports/runs/mutation-intcalc-001.jsonl`: the run artifact that `--replay` reads (commit it).
- `.gitattributes` (keeps patch files with LF line endings).

Changed:
- `eval/baselines.py`: two fixes. The sandbox call did not match `C1`, so no live run could have worked. Token counts were read from the wrong object, so every run would have recorded 0 tokens and $0. Also: a sandbox outage is now `infra_failed` with no retries, the default case date is `YYYYMMDD`, and the prompt asks for Java 17 (the sandbox JDK) instead of 21.
- `eval/tests/test_baselines.py`: one test for the new sandbox call.

## Contracts touched
- No edits to `backend/core/contracts.py`.
- Consumed `C1`, `C2`, `C6`, `C14`, `C16`.
- PIT is run with `--mutators DEFAULTS,EXPERIMENTAL_BIG_DECIMAL`, because by default it leaves `BigDecimal` arithmetic unchanged.

## Tests + real output
- `python -m pytest -q`: `58 passed, 1 warning`.
- `python eval/ci_checks.py`: banned words, samples SHA-256, secret scan all `[PASS]`.
- `python -m eval.mutation --run-id mutation-intcalc-001` against the local `sandbox-cobol` image (GnuCOBOL 3.1.2): **18 killed / 18 tested / 0 invalid, kill rate 1.0000**.
- `python -m eval.run_benchmark --replay` prints the same figures. A test blocks sockets and removes the API key to check that replay needs neither.
- Unmodified `INTCALC` in the sandbox: the date pin works, and `100.00 * 0.018 * 1 / 360` gives `0.01` (half away from zero, not banker's rounding).
- Java path in the real `sandbox-java`: PIT on a small hand-written class, 1 killed / 1 tested. The baseline caller returned `ok` for a good class and `compile` for a broken one.

How to read the kill rate:
- The mutants and the 3 cases were written together, so it shows these cases catch these mutants. It says nothing about the frozen benchmark split.
- The first run was 16/18. The two survivors changed a `SET` statement that the next `MOVE` overwrites, so no input could tell them apart. They were re-aimed at the `MOVE` statements.

## Known failures
- No translated `INTCALC` Java exists yet, so there is **no Java kill rate**.
- `--live` has not been run (needs a Gemini key). `--replay` therefore has mutation results only, no baseline token or cost figures.
- The B0/B1 prompt does not describe the `case.json` shape, and `--live` scores only compile and run success, not output parity.
- PIT's mutators do not swap `RoundingMode` constants, so a Java rounding-mode mistake needs a parity case that exposes it.
- `INTCALC` ground truth is **not committed**. A draft stays on Suhas's PC so that Swarna can label independently. `VALENGN` labels also still need Swarna (`agreed: false`), due before Phase 4B.
- `eval/intcalc_driver.cbl` is temporary until a real `INTCALC` loader exists in `sandbox-cobol`.
- The sandbox services are on an internal Docker network, so these runs used `docker run -p` on the built images, not `docker compose`.
- The fake `reports/runs/api-bench-1.jsonl` from a Phase 2 test bug was moved out of the repo.

## Open CONTRACT QUESTIONs
- `C2`: what is the agreed `inputs` shape for `INTCALC`? These cases assume `{"accounts": [{"ACCT-NUMBER": ..., ...}]}`.
- Mutation results are stored as `{"kind": "mutation", ...}` lines in `reports/runs/`. No contract covers that record. Is this format acceptable?
- The three Phase 2 questions are answered by the team lead and applied: tokens are read from `res.ledger_entry`, baselines use the shared `SandboxClient`, and `BenchmarkRunRequest` stays in `backend/audit/router.py`.

## Entry state for next phase
- Offline: `python -m eval.run_benchmark --replay`.
- Mutation run (start the two sandbox images on ports 9001 and 9002 first): `python -m eval.mutation --run-id <id> [--java <IntcalcTranslation.java>]`.
- Live baselines (needs Gemini key and `sandbox-java`): `python -m eval.run_benchmark --live --run-id <id>`.
- Needed from others: the `INTCALC` loader and fixtures (Bhuvan), a translated `INTCALC` (Manvil's pipeline), independent `INTCALC` and `VALENGN` labels (Swarna).
