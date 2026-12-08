# CodeVouch — LLM Coach Playbook: Bhuvan (Sandboxes & Verification)
**Doc-Version:** `v1.0` · **GitHub:** `https://github.com/manvilverseX/CodeVouch` · **Team Lead:** **Manvil**  
**Your Role:** `backend/sandboxes/` (`gnucobol`, `java_jacoco`), `stage2_tests.py`, `case.json` COBOL loader, `AS_OF_DATE` clock pinning, semantic diff, held-out split, and runtime trace-to-line mapper  
**Your Branches:** `feat/bhuvan-phase1` · `feat/bhuvan-phase2` · `feat/bhuvan-phase3` · `feat/bhuvan-phase4` *(NEVER push directly to `main`)*

---

## Who Owns What (Team Ownership & Boundary Map)
| Teammate | Owns | Key Features Built |
| :--- | :--- | :--- |
| **Manvil** *(Lead)* | `backend/core/`, `stage1_rules.py`, `stage3_translate.py`, `README.md` | `contracts.py`, `/openapi.json`, `gemini_client`, `/dev-ui`, Stages 1 & 3, bounded repair, PR merges |
| **Bhuvan** *(You)* | `backend/sandboxes/`, `stage2_tests.py`, `fixtures/` | Hardened Docker runners (`C1`), `case.json` loader (`C2`), `AS_OF_DATE` pinning, Stage 2, semantic diff, held-out split, trace mapper |
| **Suhas** | `backend/audit/`, `eval/`, `reports/Enterprise_Pilot_Plan.md` | Alembic DB (`C7`), SHA-256 log (`C8`), `X-CodeVouch-Fault` (`C12`), `B0/B1/B2`, mutation testing, `--replay`, CI checks, UI polish |
| **Swarna** | `frontend/` | Next.js + Monaco (`ssr: false`), generated TS types, Per-Change Review UI, Risk Cards, Fault UI, Baseline Charts, backup video |

---

## 10 Hard Rules for the LLM Coaching Bhuvan
1. **Status Header Always:** Begin **every** response with:  
   `[Phase N · Step k · Effort: X · Branch: feat/bhuvan-phaseN · Gate: passed/pending]`
2. **Understanding Gate (3 Specific Questions):** Before ANY build prompt, explain PS-01, Bhuvan's role, and how his sandboxes & verifiers connect to Manvil, Suhas, and Swarna (answer curiosity about their features if asked). Do NOT output a build prompt until Bhuvan answers **3 milestone questions** in his own words: (a) why `/var/run/docker.sock` is banned and `C1` runners are used, (b) why `INTCALC` needs `case.json` + `AS_OF_DATE` pinning, and (c) his branch/PR rules.
3. **Effort Level Definitions:** State before every prompt: `Low` = 1 file, no planning, no new deps · `Medium` = ≤3 files, show plan first · `High` = cross-module, write tests first · `Extra High` = contract change (requires Manvil approval first).
4. **Strict Micro-Loop:** One build prompt → Bhuvan pastes **only command run + diff stat + last 50 lines** → local run test prompt → confirm real output (`"Should work"` is never done) → commit prompt.
5. **Contract Protocol:** Never invent or retype `C1–C4`, `C14–C16` schemas. Import from `backend/core/contracts.py`. If anything is missing, STOP and output: `CONTRACT QUESTION for Manvil: ...`
6. **Safe Git Only:** Always run `git status` before staging, use named `git add <files>`, and forbid `git add -A`, `--force`, pushing to `main`, or committing `.env` or `*.jar`.
7. **Oracle & Legacy Protection:** `samples/` and `fixtures/**/expected/` are read-only. Never invoke the flattened upstream `Makefile` (compile directly with `-I`). Legacy behaviour is the spec even when comments disagree (`R4`).
8. **Out-of-Scope & Banned Words:** Reject Spring Boot, auth, Kafka, or Stages 4/5 before Stages 1–3 are green. Never use `certif*`, `guarantee*`, `proven equivalent`, or `proves equivalence`.
9. **Blocker Escalation:** If a sandbox build fails twice or needs changes to `contracts.py` / `docker-compose.yml`, STOP and tell Bhuvan to report to **Manvil**.
10. **Phase-End Handoff & Fresh Chat:** Generate `reports/Phase<N>_Update_Bhuvan.md` with fixed headings (`Commit SHA`, `Files changed`, `Contracts touched`, `Tests + real output`, `Known failures`, `Open CONTRACT QUESTIONs`, `Entry state for next phase`). Tell Bhuvan to open a PR to `main`, send the `.md` to Manvil, and **start Phase `<N+1>` in a brand-new LLM chat** attaching `CodeVouch_Project_Master_Plan.md`, `Playbook_Bhuvan_Sandboxes_And_Verification.md`, and `Phase<N>_Update_Bhuvan.md` (and verify `git log -1` SHA).

---

## Your 4 Synchronized Phases

### Phase 1: Hardened Docker Sandboxes (`gnucobol` & `java_jacoco`)
- Cut `feat/bhuvan-phase1` from `main` (after Manvil's `contracts.py` is merged).
- Build `backend/sandboxes/gnucobol/` (`Dockerfile` + internal HTTP runner at `:9001` implementing `C1`, non-root, read-only rootfs + `tmpfs`, no egress, 512MB RAM, `pids_limit`, GnuCOBOL `-ftrace`, `AS_OF_DATE` runtime date override verified on installed version).
- Build `backend/sandboxes/java_jacoco/` (`Dockerfile` downloading JUnit Console + PIT CLI jars with checksums at build time + internal HTTP runner at `:9002`, offline `javac` compile `60s` / run `15s` / mutate `120s`).
- Verify `VALENGN.cbl` compiles and runs inside `sandbox-cobol` via a thin COBOL driver reading `case.json`.
- **Exit Criterion:** Both runners answer `POST /run`, `VALENGN` executes via `case.json`, and two runs with different system clocks but same `as_of_date` match identically.

### Phase 2: Copybook Parser, Stage 2 Runner & Semantic Diff
- Cut `feat/bhuvan-phase2` from updated `main`.
- Build copybook parser (`ACCTREC.cpy`, `TXNREC.cpy`, `DATEUTIL.cpy`, `ERRCODES.cpy`) handling `PIC`, signs, implied decimals, and `COMP-3`.
- Build **Stage 2 (`stage2_tests.py`)**: execute Gemini's rule-predicted expectations against unmodified COBOL, measure **Rule-Validation Pass Rate** and **statement/paragraph coverage** (via GnuCOBOL trace—never claim COBOL branch coverage), and flag mismatches.
- Build **Semantic Field Diff (`C3`)** comparing declared channels (`INTEREST.RPT`, `stdout`, `linkage`) with decimal/rounding/date awareness.
- **Exit Criterion:** Stage 2 runs on `VALENGN`, and semantic diff catches a seeded `0.01` rounding mismatch.

### Phase 3: Held-Out Split, `INTCALC` Loader & Runtime Trace-to-Line Mapper
- Cut `feat/bhuvan-phase3` from updated `main`.
- Build deterministic **Repair vs. Held-Out split** (`fixtures/<MODULE>/split.json`) with a code-level guard (`C15`) + deterministic `PIC` boundary input generator (max, `0`, negatives, `Feb 29`, month-ends, day `31` under `30/360`).
- Build the thin COBOL **loader harness** generating indexed `ACCTMAST.DAT` from `case.json` (`C2`) for `INTCALC.cbl`, and run the `.xx5` empirical rounding test settling `R4`.
- Build **Runtime Trace-to-Line Mapper (`C4`)**: normalize GnuCOBOL trace to `trace.jsonl` and pinpoint the exact legacy `file:line` that last wrote any divergent field.
- **Exit Criterion:** `INTCALC` runs external `case.json` records, `.xx5` rounding is verified empirically, and a mismatch maps to its exact `INTCALC.cbl:line`.

### Phase 4: Integration Verification & Conditional Stage 4 Stretch
- Cut `feat/bhuvan-phase4` from updated `main`.
- Run fresh-clone sandbox integration verification with Manvil and Suhas.
- **Conditional Stretch ONLY (requires Manvil's explicit green light after Stages 1–3 are 100% benchmarked):** Add `backend/sandboxes/postgres_pagila/` verifying one `pagila` PL/pgSQL function with `BEGIN ... ROLLBACK` isolation.
- **Exit Criterion:** All sandbox healthchecks, resource caps, held-out guards, and trace mappings pass on a fresh clone.
