# Compliance with the master plan

Checked on 2026-12-13 against [`CodeVouch_Project_Master_Plan.md`](CodeVouch_Project_Master_Plan.md) v1.0.
The plan is the source of the requirements. This file records what exists, how it was checked and what is missing.

| Status | Meaning |
| :--- | :--- |
| **Verified** | Implemented, and a check was run against it on the date above |
| **Not fully verified** | Implemented, with a part that has not been exercised |
| **Partial** | Some of the requirement is missing |
| **Blocked** | Needs a person or an outside account |

"Sandbox check" means it ran in the real COBOL and Java containers. Results that
depend on Gemini come from the recorded benchmark and from one live INTCALC run on that date (`b2e780ee`).

## PS-01 requirements

| Requirement | Status | Evidence | What is missing | Needs |
| :--- | :--- | :--- | :--- | :--- |
| **PS-01.1** One working workflow on public code, with a timed manual verification (n=1) | Partial | VALENGN and INTCALC run through all three stages; `eval/manual_check.py` verified live in Docker against `VALENGN-0001` and `INTCALC-0001` (tested into `/tmp`) | A timed human verification session recorded in `reports/manual_checks/` is pending (`Baseline` shows `"Not recorded"` until one is saved) | A person: run `docker compose run --rm -T -i backend python -m eval.manual_check --module INTCALC --case INTCALC-0001` (`docs/HUMAN_TASKS.md`) |
| **PS-01.2** Gemini through `google-genai`, pinned models, Vertex AI switch | Partial | Defaults updated to supported `gemini-3.5-flash-lite`; `eval/vertex_smoke.py` ready (`dry-run` tested) | Live Vertex AI call and live re-run with updated prompts have not been run | Owner: run `python -m eval.vertex_smoke --confirm-paid` after GCP sign-in |
| **PS-01.3** Executable checks and source traceability | Verified (code) / Pending live check | Method-level `ChangeUnit` splitter checks `@cobol` paragraph names against COBOL source; `candidate_lines` links diffs to Java ranges; `stage3_completed` logs `whole_java_sha256` | Prompt additions (`@cobol` markers and general edited-PIC sign rule) not yet measured in a live Gemini run | Optional live Gemini verification run |
| **PS-01.4** Human review: accept, edit, reject | Verified | Multi-unit `TestClient` API tests (`test_change_units.py`) and live 3-unit real-sandbox Accept + Edit check (`rechecked` neighbours preserved, old saved DB runs normalized via `_normalize_run`) | | |
| **PS-01.5** Fair baselines, all runs reported, offline replay | Partial | 30 of 30 runs in `reports/runs/final_remediation` replay identically; `eval/acceptance.py` and `--human-acceptance` report human-accepted parity separately; `fixtures_v2/` has 10+10 inputs per module | Old `final_remediation` runs lack Java artifacts; human acceptance & live `fixtures_v2/` suite pending | Reviewer acceptance on a new artifact-backed suite (`docs/HUMAN_TASKS.md`) |

## Contracts

| Contract | Status | Evidence | Notes |
| :--- | :--- | :--- | :--- |
| **C1** Sandbox API and limits | Verified | `test_sandbox_hardening.py`, Compose limits, sandbox check | A stopped sandbox gives `SANDBOX_UNAVAILABLE` and leaves saved evidence unchanged |
| **C2** Canonical fixtures | Verified | `test_contracts.py`, `fixtures/` | A run without saved inputs is refused. It is never checked against substitute inputs |
| **C3** Parity results and differences | Verified | `test_semantic_diff.py`, sandbox check | A `%` after the rate in the Java report is ignored, because COBOL leaves it out |
| **C4** Line numbers and traces | Verified | `test_trace_mapper.py` | 1-based physical lines |
| **C5** IDs made by the backend | Verified | `test_contracts.py`, saved runs | |
| **C6** Ground truth by two people | Blocked | Packets and explicit two-step `--pairs` reconciliation exist (`eval/ground_truth/packets/`, `eval/adjudicate_stage1.py`, `test_human_tools.py`); no automatic line-overlap agreement is permitted | VALENGN is labelled by one person. INTCALC is labelled only by "CodeVouch-Audit", which is not a person. Scoring refuses unagreed labels | Two people: label blindly, review suggested pairs with `--pairs`, and write a new agreed file |
| **C7** One migration chain | Verified | `test_audit_and_faults.py`. A copy of a real database upgraded from 0001 to 0002 with its runs intact | Migrations run when the backend starts |
| **C8** Audit hash chain | Verified | `test_audit_and_faults.py`. The chains of all four saved runs were recomputed | SHA-256 in the backend and in the browser |
| **C9** States and error envelope | Verified | `test_changes_review.py`, `test_run_lifecycle.py` | Runs can now also be `running` and `failed` |
| **C10** CORS and base URLs | Verified | Browser check on another port pair | The browser URL is fixed when the frontend is built |
| **C11** `/dev-ui` boundary | Verified | `test_api.py` | 404 when `APP_ENV=demo` |
| **C12** Fault injection | Verified | `test_audit_and_faults.py`, `test_gemini_client.py` | Off in production |
| **C13** One Gemini client | Verified | `eval/baselines.py`, `test_baselines.py` | Same temperature, seed, ledger and retries for B0, B1 and B2 |
| **C14** Mutation testing | Verified | Sandbox check: COBOL 18/18 and 10/10 detected. Java 105/240 and 68/109 on original splits; `fixtures_v2/` PIT (`reports/runs/v2_mutation/`): `rem-valengn-B2-1` matched 19/20 (PIT 83/123 = 0.6748), `rem-intcalc-B2-1` matched 18/20 (PIT 104/240 = 0.4333) | Original Java counts reflect other translations; `fixtures_v2/` PIT ran on matching green cases only (`VALENGN-V2-0016`, `INTCALC-V2-0006`, `INTCALC-V2-0010` mismatched) |
| **C15** Held-out isolation | Verified | `test_fixture_split.py`, `test_audit_top5.py`, `test_pipeline_arm.py` | The repair loop stops if it is given a held-out case |
| **C16** Java packaging | Verified | `test_stage3_translate.py`, `test_clock_pinning.py`, sandbox check | |

## Phases

| Phase | Status | Exit criteria | What is missing |
| :--- | :--- | :--- | :--- |
| **1. Foundation** | Verified | A clean copy starts with one command and all five services become healthy. VALENGN runs in the sandbox. The frontend builds | |
| **2. Walking skeleton** | Partial | A complete VALENGN run is saved, and review updates its state | The VALENGN ground truth has one annotator (C6) |
| **3. Hero demo and proof depth** | Partial | The rounding comment is contradicted by the program: exact interest 0.005 gives 0.01 (sandbox check). Differences map to lines. Replay works offline | INTCALC ground truth (C6). INTCALC matched all held-out inputs in 4 of 5 recorded runs. The one live run was escalated: 5 of 6 held-out, 12 of 13 repair |
| **4. Benchmarks and freeze** | Partial | 30 runs, results, pilot plan, README and baseline screen are done. A clean copy passes replay | The labelled backup video. A full live demo from a clean copy, which needs a paid Gemini run |

The optional Stage 4 (`pagila`) was not started. Its condition, Stages 1 to 3 fully green, is not met.

## Open items, most important first

1. Live runs on the final code. INTCALC has one (`b2e780ee`), which was escalated because of a sign error in the
   Java. VALENGN has none on this version. Recording of the served model, retries, raw replies and repair scores
   was added after that run and has not been used live.
2. Two people label the rules for VALENGN and INTCALC, then run the reconciliation.
3. Time one manual verification.
4. Record the backup video and label it.
5. One Vertex AI run, or say in the demo that it has not been tested live.
6. Move to a supported Next.js version before any deployment.
