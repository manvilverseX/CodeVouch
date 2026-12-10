# Phase 4 Update — Suhas (Eval & Audit)

## Commit SHA
- **Branch:** `feat/suhas-phase4`, cut from `feat/suhas-phase3` (`abab4b4`) because Phase 3 is not merged into `main`.
- **Commits:** `11082e8` (code, results, pilot plan), then `8647672` merging `main` (PR #10).

## Files changed
- `eval/pipeline_arm.py` (new): B2 pipeline arm, held-out scoring, INTCALC COBOL oracle
- `eval/baselines.py`: arms `B0`/`B1`/`B2`, held-out cases kept out of every arm, `B0`/`B1` use the same model as `B2`
- `eval/run_benchmark.py`: `N=5` and all three arms by default, held-out and rollback columns, `--out`
- `eval/mutation.py`: COBOL request builder split out so scoring can reuse it
- `backend/audit/router.py`: `POST /api/benchmarks/run` accepts `B2`
- `eval/RESULTS.md` (new, generated), `reports/Enterprise_Pilot_Plan.md` (new)
- Tests: `eval/tests/test_pipeline_arm.py` (new), `eval/tests/test_run_benchmark.py`

## Contracts touched
None.

## Tests + real output
- `pytest`: 66 passed, 1 warning (after the merge). `eval/ci_checks.py`: all 3 passed.
- Real sandboxes, hand-written Java, no model: `INTCALC` wrong report → `mismatch`; code that does not compile → `candidate_error`; `VALENGN` wrong output → `mismatch`.
- Fresh clone at `8647672`: tests and checks pass, and `--replay --out` reproduces `eval/RESULTS.md`.
- **No model has been called. `eval/RESULTS.md` records 0 of 30 scored runs.**

## Known failures (found, not fixed: other owners)
1. **Manvil:** `backend/stages/stage3_translate.py` runs Java with `args=["case.json","out"]` but collects `INTEREST.RPT` from the top folder. Confirmed in `sandbox-java`: with `out` the report is not returned; with `.` it is. An `INTCALC` translation that follows the prompt would show as a mismatch.
2. **Manvil / Bhuvan:** for `INTCALC` the pipeline sends only `case.json` to `sandbox-cobol`, with no source or input file (from reading the code). The benchmark works around this with `eval/intcalc_driver.cbl`; the UI path does not.
3. **Manvil:** neither the `B2` prompt nor the `B0`/`B1` prompt describes the layout of `case.json`, so translations are unlikely to read their inputs. All arms need the same added text before scored runs.
4. **Bhuvan:** no `fixtures/<MODULE>/` or `split.json` exists. The benchmark takes one JSON list of `C2` cases (`--cases`) and uses each case's `split`.

5. **Manvil:** only the `B2` prompt has module hints (`INTCALC` rounding and day-count rules; `VALENGN` required imports, added in PR #10). `B0`/`B1` do not get them, which favours `B2`. Match the prompts or report the difference.

## To decide (Manvil)
- The protocol's headline figure is for human-accepted translations. Automated `N=5` runs have no accept step. Report them as unreviewed, or add a review step?

## Open CONTRACT QUESTIONs
None.

## Entry state for next phase
Scored runs need, in order: fixes 1, 3 and 5, fixtures with a frozen split, `agreed: true` labels (Swarna), and `GEMINI_API_KEY` in `.env`. Then, with sandboxes up:

```
python -m eval.run_benchmark --live --run-id r1 --module INTCALC --cases <fixtures.json>
python -m eval.run_benchmark --live --run-id r2 --module VALENGN --cases <fixtures.json>
python -m eval.run_benchmark --replay --out eval/RESULTS.md
```

Not done: UI polish for Baseline Showdown and Risk Cards (pairing with Swarna).
