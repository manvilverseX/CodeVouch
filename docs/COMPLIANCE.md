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
| **PS-01.1** One working workflow on public code, with a timed manual verification (n=1) | Partial | VALENGN and INTCALC run through all three stages. Sample hashes are checked in CI | The manual verification has never been timed. The recorded 80 s is the time of the product itself | A team member: time one manual check and record it in `eval/PROTOCOL.md` |
| **PS-01.2** Gemini through `google-genai`, pinned models, Vertex AI switch | Not fully verified | `backend/core/gemini_client.py`, and 30 recorded runs that asked for `gemini-2.5-flash` | Google has redirected that model to `gemini-3.5-flash-lite` since 2026-12-01, so the pin no longer holds. New runs record the model that answered. Vertex AI is covered only by tests with a fake client | A decision on which supported model to pin. A Google Cloud project: one live run with `GEMINI_PROVIDER=vertex_ai` |
| **PS-01.3** Executable checks and source traceability | Partial | Rules cite checked line ranges. Differences and COBOL traces map to file and line (`test_trace_mapper.py`, `test_stage2_wiring.py`) | Generated Java is traced at the level of the whole class. There is no line map from the translator, and the interface says so | Code, if finer change units are wanted |
| **PS-01.4** Human review: accept, edit, reject | Verified | Sandbox check: edit ran the comparison again (20/20), broken Java lost its evidence, accepting it without a reason was refused, and the ledger stayed intact | One change unit per program, so a reviewer decides on the whole class | Code, optional |
| **PS-01.5** Fair baselines, all runs reported, offline replay | Verified | 30 of 30 runs in `reports/runs/final_remediation`. Replay recomputes the published table | The records of this suite have `commit_sha: unknown`, and its Java files were not kept. Only the earlier `remediation` suite has full artifacts | Nothing can restore them. Keep both for any new suite |

## Contracts

| Contract | Status | Evidence | Notes |
| :--- | :--- | :--- | :--- |
| **C1** Sandbox API and limits | Verified | `test_sandbox_hardening.py`, Compose limits, sandbox check | A stopped sandbox gives `SANDBOX_UNAVAILABLE` and leaves saved evidence unchanged |
| **C2** Canonical fixtures | Verified | `test_contracts.py`, `fixtures/` | A run without saved inputs is refused. It is never checked against substitute inputs |
| **C3** Parity results and differences | Verified | `test_semantic_diff.py`, sandbox check | A `%` after the rate in the Java report is ignored, because COBOL leaves it out |
| **C4** Line numbers and traces | Verified | `test_trace_mapper.py` | 1-based physical lines |
| **C5** IDs made by the backend | Verified | `test_contracts.py`, saved runs | |
| **C6** Ground truth by two people | Blocked | Packets and the reconciliation tool exist (`eval/ground_truth/packets/`, `test_stage1_adjudication.py`) | VALENGN is labelled by one person. INTCALC is labelled only by "CodeVouch-Audit", which is not a person. No precision or recall may be reported until two people have labelled and agreed |
| **C7** One migration chain | Verified | `test_audit_and_faults.py`. A copy of a real database upgraded from 0001 to 0002 with its runs intact | Migrations run when the backend starts |
| **C8** Audit hash chain | Verified | `test_audit_and_faults.py`. The chains of all four saved runs were recomputed | SHA-256 in the backend and in the browser |
| **C9** States and error envelope | Verified | `test_changes_review.py`, `test_run_lifecycle.py` | Runs can now also be `running` and `failed` |
| **C10** CORS and base URLs | Verified | Browser check on another port pair | The browser URL is fixed when the frontend is built |
| **C11** `/dev-ui` boundary | Verified | `test_api.py` | 404 when `APP_ENV=demo` |
| **C12** Fault injection | Verified | `test_audit_and_faults.py`, `test_gemini_client.py` | Off in production |
| **C13** One Gemini client | Verified | `eval/baselines.py`, `test_baselines.py` | Same temperature, seed, ledger and retries for B0, B1 and B2 |
| **C14** Mutation testing | Verified | Sandbox check: COBOL 18/18 and 10/10 detected. Java 105/240 and 68/109 on saved translations | Java results depend on the translation. The published 93/216 and 66/112 belong to other translations |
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
