# CodeVouch — Handoff (Suhas: eval + audit)

## What it is
Evidence-driven COBOL → Java (`BigDecimal`) modernization with a 3-stage evidence chain. Full spec: `docs/CodeVouch_Project_Master_Plan.md`. Suhas owns `backend/audit/` and `eval/`.

## How to run / test (Git Bash, from repo root)
```
.venv/Scripts/python.exe -m pytest -v
.venv/Scripts/python.exe eval/ci_checks.py
.venv/Scripts/python.exe eval/baselines.py --arm B0 --module VALENGN --run-id my-run   # needs gemini_client + sandbox-java
.venv/Scripts/python.exe -m eval.run_benchmark --replay                                 # offline, no API key
.venv/Scripts/python.exe -m eval.mutation --run-id my-mutation                          # needs sandbox images on :9001/:9002
.venv/Scripts/python.exe eval/adjudicate_stage1.py --gt eval/ground_truth/valengn_rules.json --extracted <rules.json> --adjudications <adj.json>
```
Use forward slashes in Git Bash. The agent's sandbox can't run `TestClient` tests, so run the full suite locally.

## Done
- Phase 1: Alembic audit DB, SHA-256 hash-chained log, `GET /api/runs/{id}/audit`, fault injection (`X-CodeVouch-Fault`), `eval/PROTOCOL.md`, pricing, CI checks.
- Phase 2 (branch `feat/suhas-phase2`, uncommitted): VALENGN ground truth (13 rules), Stage 1 Precision/Recall script, B0/B1 baselines, `POST /api/benchmarks/run`. Tests: 18 passed, 1 skipped.

- Phase 3 (branch `feat/suhas-phase3`): 18 INTCALC COBOL mutants (18/18 killed on 3 cases), PIT path, `--replay`/`--live`, two `baselines.py` fixes. Details: `reports/Phase3_Update_Suhas.md`.

## Pending
- Swarna's independent VALENGN labels → agreement rate → `agreed: true` (due before Phase 4B).
- Live B0/B1 run on VALENGN (needs a Gemini key).
- INTCALC ground truth: independent labels from Suhas and Swarna (not committed yet).
- Java kill rate once a translated `INTCALC` exists.
