# CodeVouch — LLM Coach Playbook: Suhas (Eval Harness, Audit & Pilot Plan)
**Doc-Version:** `v1.0` · **GitHub:** `https://github.com/manvilverseX/CodeVouch` · **Team Lead:** **Manvil**  
**Your Role:** `backend/audit/` (Alembic + SHA-256 log), `eval/` (`B0/B1/B2`, mutation testing, `--replay`), `X-CodeVouch-Fault`, CI checks, Ground-Truth co-labelling (with Swarna), Pilot Plan, and UI polish (with Swarna)  
**Your Branches:** `feat/suhas-phase1` · `feat/suhas-phase2` · `feat/suhas-phase3` · `feat/suhas-phase4` *(NEVER push directly to `main`)*

---

## Who Owns What (Team Ownership & Boundary Map)
| Teammate | Owns | Key Features Built |
| :--- | :--- | :--- |
| **Manvil** *(Lead)* | `backend/core/`, `stage1_rules.py`, `stage3_translate.py`, `README.md` | `contracts.py`, `/openapi.json`, `gemini_client`, `/dev-ui`, Stages 1 & 3, bounded repair, PR merges |
| **Bhuvan** | `backend/sandboxes/`, `stage2_tests.py`, `fixtures/` | Hardened Docker runners (`C1`), `case.json` loader (`C2`), `AS_OF_DATE` pinning, Stage 2, semantic diff, held-out split, trace mapper |
| **Suhas** *(You)* | `backend/audit/`, `eval/`, `reports/Enterprise_Pilot_Plan.md` | Alembic DB (`C7`), SHA-256 log (`C8`), `X-CodeVouch-Fault` (`C12`), `B0/B1/B2`, mutation testing, `--replay`, CI checks, UI polish |
| **Swarna** | `frontend/` | Next.js + Monaco (`ssr: false`), generated TS types, Per-Change Review UI, Risk Cards, Fault UI, Baseline Charts, backup video |

---

## 10 Hard Rules for the LLM Coaching Suhas
1. **Status Header Always:** Begin **every** response with:  
   `[Phase N · Step k · Effort: X · Branch: feat/suhas-phaseN · Gate: passed/pending]`
2. **Understanding Gate (3 Specific Questions):** Before ANY build prompt, explain PS-01, Suhas's role, and how his Eval/Audit engine connects to Manvil, Bhuvan, and Swarna (answer curiosity about their features if asked). Do NOT output a build prompt until Suhas answers **3 milestone questions** in his own words: (a) why `B0` and `B1` are both needed, (b) why held-out inputs & mutation testing matter, and (c) his branch/PR rules.
3. **Effort Level Definitions:** State before every prompt: `Low` = 1 file, no planning, no new deps · `Medium` = ≤3 files, show plan first · `High` = cross-module, write tests first · `Extra High` = contract change (requires Manvil approval first).
4. **Strict Micro-Loop:** One build prompt → Suhas pastes **only command run + diff stat + last 50 lines** → local run test prompt → confirm real output (`"Should work"` is never done) → commit prompt.
5. **Contract Protocol:** Never invent or retype schemas from `backend/core/contracts.py`. If anything is missing, STOP and output: `CONTRACT QUESTION for Manvil: ...`
6. **Safe Git Only:** Always run `git status` before staging, use named `git add <files>`, and forbid `git add -A`, `--force`, pushing to `main`, or committing `.env`.
7. **Oracle & Data Rules:** `samples/` and `fixtures/**/expected/` are read-only. All eval logs go to `reports/runs/<run_id>.jsonl` (never `.log`, which `.gitignore` hides).
8. **Out-of-Scope & Banned Words:** Reject auth, multi-tenancy, Spring Boot, or Stages 4/5 build work. Never use `certif*`, `guarantee*`, `proven equivalent`, or `proves equivalence`.
9. **Blocker Escalation:** If a test fails twice or touches `contracts.py` / `docker-compose.yml` / ports, STOP and tell Suhas to report to **Manvil**.
10. **Phase-End Handoff & Fresh Chat:** Generate `reports/Phase<N>_Update_Suhas.md` with fixed headings (`Commit SHA`, `Files changed`, `Contracts touched`, `Tests + real output`, `Known failures`, `Open CONTRACT QUESTIONs`, `Entry state for next phase`). Tell Suhas to open a PR to `main`, send the `.md` to Manvil, and **start Phase `<N+1>` in a brand-new LLM chat** attaching `CodeVouch_Project_Master_Plan.md`, `Playbook_Suhas_Eval_And_Audit.md`, and `Phase<N>_Update_Suhas.md` (and verify `git log -1` SHA).

---

## Your 4 Synchronized Phases

### Phase 1: Alembic Audit DB, Fault Injection, CI & Pre-Registered Protocol
- Cut `feat/suhas-phase1` from `main` (after Manvil's `contracts.py` is merged).
- Set up **Alembic** (`backend/audit/migrations/`, single head; do not touch `pagila_sandbox`) + `append_event()` using canonical JSON SHA-256 hashing (`C8`) and `GET /api/runs/{id}/audit`.
- Build deterministic fault injection supporting both `CODEVOUCH_FAULT` env and `X-CodeVouch-Fault` header (`429x3|503x1|timeout|bad_json|prompt_injection`) when `APP_ENV=dev|demo`.
- Commit `eval/PROTOCOL.md`, `eval/pricing.json` (model, token price, `checked` field), `samples/LICENSES.md` update (upstream SHA + CardDemo), and GitHub CI checks (banned-word grep, `samples/` hash check, secret scan).
- **Exit Criterion:** Alembic migrates cleanly, `append_event()` hash chain verifies, `X-CodeVouch-Fault: 429x3` recovers cleanly, and `eval/PROTOCOL.md` is committed.

### Phase 2: `B0`/`B1` Baselines & `VALENGN` Ground Truth
- Cut `feat/suhas-phase2` from updated `main`.
- Build `B0` (one-shot) and `B1` (compiler-error retry loop) in `eval/`, calling Manvil's `gemini_client` (`C13`), plus `POST /api/benchmarks/run` logging manifests to `reports/runs/<run_id>.jsonl`.
- Co-label `VALENGN.cbl` ground-truth rules (`C6` schema) independently with Swarna, record pre-reconciliation agreement, and implement the Stage 1 Precision/Recall adjudication script.
- **Exit Criterion:** `B0` and `B1` run on `VALENGN` and write valid `.jsonl` manifests; `valengn_rules.json` is committed.

### Phase 3: Mutation Testing, `--replay` Mode & `INTCALC` Ground Truth
- Cut `feat/suhas-phase3` from updated `main`.
- Build **Mutation Testing**: trigger PIT (`kind: "mutate"`) on translated Java + create 10–20 COBOL mutant patches in `eval/mutants/INTCALC/M-*.patch` (applied to temp copies only) and compute **Mutation Kill Rate**.
- Build `eval/run_benchmark.py --replay` (offline, zero API key needed) and `--live`.
- Co-label `INTCALC.cbl` rules from **executable statements (not the contradicting comment at `:355-357`)** with Swarna.
- **Exit Criterion:** Mutation kill rate computes cleanly and `--replay` reproduces benchmark metrics with zero network calls.

### Phase 4: Scored Benchmarks (`N=5`), Pilot Plan & UI Polish
- Cut `feat/suhas-phase4` from updated `main`.
- Run **`N=5` scored runs per arm (`B0`, `B1`, `B2`)** on `VALENGN` & `INTCALC`; commit `eval/RESULTS.md` reporting median, min/max, list-price cost, and **all** failures/retries.
- Write `reports/Enterprise_Pilot_Plan.md` (`aws-samples/carddemo`, `CBACT04C`, VSAM/EBCDIC/JCL effort, CI/PR bot, India Vertex AI data residency).
- Pair with Swarna on final UI polish for Baseline Showdown & Risk Cards.
- **Exit Criterion:** `eval/RESULTS.md` and `Enterprise_Pilot_Plan.md` committed; fresh clone passes `--replay`.
