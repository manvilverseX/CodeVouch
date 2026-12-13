# CodeVouch — Handoff (Suhas: eval + audit)

> **Kept as a record of 2026-12-10.** The open items and the "0 of 30 scored runs" status below are out of date: all 30 runs were scored later, and the sandboxes now start with `docker compose up`. For the current state see `README.md` and `docs/COMPLIANCE.md`.

Updated 2026-12-10. Branch `feat/suhas-phase4` (includes Phase 3 and `main` up to PR #10; neither Suhas phase is merged into `main` yet).

## What it is
Evidence-driven COBOL → Java (`BigDecimal`) modernization with a 3-stage evidence chain. Full spec: `docs/CodeVouch_Project_Master_Plan.md`. Suhas owns `backend/audit/` and `eval/`.

## Where things stand
- The benchmark runs arms `B0` (one call), `B1` (retries on errors) and `B2` (full pipeline), scored the same way on held-out cases the arm never sees.
- **No model has been called: `eval/RESULTS.md` records 0 of 30 scored runs.** There are no parity or cost numbers to quote.
- `B2` has only run against stand-ins. Scoring has rejected wrong and non-compiling Java in the real sandboxes; a correct match has not been seen there.

## Done
- Phase 1: Alembic audit DB, SHA-256 hash-chained log, `GET /api/runs/{id}/audit`, fault injection (`X-CodeVouch-Fault`), `eval/PROTOCOL.md`, pricing, CI checks.
- Phase 2: VALENGN ground truth (13 rules), Stage 1 Precision/Recall script, `B0`/`B1` baselines, `POST /api/benchmarks/run`.
- Phase 3: 18 INTCALC COBOL mutants (18/18 killed on 3 cases), PIT path, `--replay`/`--live`. Details: `reports/Phase3_Update_Suhas.md`.
- Phase 4: `B2` arm, held-out scoring, `eval/RESULTS.md`, `reports/Enterprise_Pilot_Plan.md`. Details: `reports/Phase4_Update_Suhas.md`.

## Needed before scored runs
| Who | What |
|---|---|
| Manvil | `stage3_translate.py` runs Java with output folder `out` but collects `INTEREST.RPT` from the top folder, so a correct `INTCALC` report is lost |
| Manvil | The `INTCALC` pipeline sends `sandbox-cobol` only `case.json` (no source or input file) |
| Manvil + Suhas | Describe the `case.json` layout in every arm's prompt |
| Manvil + Suhas | Only the `B2` prompt has module hints (rounding and day-count rules, required imports). Give `B0`/`B1` the same, or report the difference |
| Manvil | Automated runs have no human accept step: report as unreviewed, or add one? |
| Bhuvan | `fixtures/<MODULE>/` with a frozen repair / held-out split |
| Swarna | Independent VALENGN and INTCALC labels → agreement rate → `agreed: true`; UI polish pairing |
| Suhas | INTCALC labels; `GEMINI_API_KEY` in `.env` (never commit it) |

Later: Java mutation kill rate, once a translated `INTCALC` exists.

## How to run / test (Git Bash, from repo root)
```
.venv/Scripts/python.exe -m pytest -v
.venv/Scripts/python.exe eval/ci_checks.py
.venv/Scripts/python.exe -m eval.run_benchmark --replay --out eval/RESULTS.md          # offline, no API key
.venv/Scripts/python.exe -m eval.run_benchmark --live --run-id r1 --module INTCALC   # costs money; uses fixtures/INTCALC + split.json, scores all held-out cases
.venv/Scripts/python.exe -m eval.mutation --run-id my-mutation                          # needs sandboxes on :9001/:9002
.venv/Scripts/python.exe eval/adjudicate_stage1.py --gt eval/ground_truth/valengn_rules.json --extracted <rules.json> --adjudications <adj.json>
```
Sandboxes for local runs (the compose network has no host ports, so start them directly):
```
export MSYS_NO_PATHCONV=1
docker run -d --rm --name cv-cobol -p 9001:9001 --read-only --tmpfs /tmp --tmpfs /work:rw,exec,size=64m,mode=1777 cv-sandbox-cobol
docker run -d --rm --name cv-java  -p 9002:9002 --read-only --tmpfs /tmp --memory 512m cv-sandbox-java
```
Use forward slashes in Git Bash. For `INTCALC`, every COBOL run (Stage 3, held-out scoring for all arms, mutation testing, the R4 check) goes through one loader: `build_intcalc_run_request` in `backend/sandboxes/gnucobol/intcalc_driver.py`, which validates each account against `ACCTREC.cpy` and builds `ACCTMAST.DAT`. Java always gets `out/` (pre-created) as `args[1]`.
