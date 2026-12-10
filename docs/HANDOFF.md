# CodeVouch — Handoff (Suhas: eval + audit)

## What it is
Evidence-driven COBOL → Java (`BigDecimal`) modernization with a 3-stage evidence chain. Full spec: `docs/CodeVouch_Project_Master_Plan.md`. Suhas owns `backend/audit/` and `eval/`.

## How to run / test (Git Bash, from repo root)
```
.venv/Scripts/python.exe -m pytest -v
.venv/Scripts/python.exe eval/ci_checks.py
.venv/Scripts/python.exe eval/baselines.py --arm B0 --module VALENGN --run-id my-run   # needs gemini_client + sandbox-java
.venv/Scripts/python.exe eval/adjudicate_stage1.py --gt eval/ground_truth/valengn_rules.json --extracted <rules.json> --adjudications <adj.json>
```
Use forward slashes in Git Bash. The agent's sandbox can't run `TestClient` tests, so run the full suite locally.

## Done
- Phase 1: Alembic audit DB, SHA-256 hash-chained log, `GET /api/runs/{id}/audit`, fault injection (`X-CodeVouch-Fault`), `eval/PROTOCOL.md`, pricing, CI checks.
- Phase 2 (branch `feat/suhas-phase2`, uncommitted): VALENGN ground truth (13 rules), Stage 1 Precision/Recall script, B0/B1 baselines, `POST /api/benchmarks/run`. Tests: 18 passed, 1 skipped.

## Pending
- Swarna's independent VALENGN labels → agreement rate → `agreed: true`.
- Live B0/B1 run on VALENGN (blocked on Manvil's `gemini_client` + Bhuvan's `sandbox-java`).
- Answers to the contract questions in `reports/Phase2_Update_Suhas.md`.
- Phase 3: mutation testing, `--replay`, INTCALC ground truth.
