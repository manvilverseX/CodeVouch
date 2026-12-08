# CodeVouch — Project Master Plan
**Doc-Version:** `v1.0` *(Only the version committed in `docs/` on `main` is authoritative)*  
**Challenge:** Code Red '26 · Track 1 · Problem Statement 01 ("Verified AI Modernization of Legacy Code")  
**Challenge Provider:** Niveus Solutions (NTT DATA's Google Cloud Business Unit)  
**Official Challenge URL:** `https://www.codered26.xyz/tracks/track-1/problems/ps-1`  
**GitHub Repository:** `https://github.com/manvilverseX/CodeVouch`  
**License:** MIT License

> **Document Purpose:** Single source of truth for **CodeVouch**. Anyone joining or taking over midway can understand the business problem, official rules, repo facts, cross-team contracts (`C1–C16`), hardened architecture, and 4-phase team plan from this file alone.

---

## 1. Challenge Provider & Business Context
**Niveus Solutions** (acquired by **NTT DATA** to expand its global Google Cloud Business Unit) specializes in Google Cloud Platform (GCP)–native **application, data, and infrastructure modernization**, security, and **GenAI (Gemini / Vertex AI)** solutions across regulated enterprise verticals—especially **banking/financial services, retail, manufacturing, automotive, and logistics**.

### The Verification & Trust Bottleneck
Enterprises run critical operations on undocumented legacy modules (COBOL, PL/I, RPG, older Java, or stored procedures) with little or no test coverage. Generative AI can rewrite legacy code in seconds, **but compilation is not correctness**. A plausible AI translation can compile cleanly while silently breaking decimal rounding (`₹10.50` vs. `₹10.49`), day-count conventions (`ACT/360` vs. `ACT/365` vs. `30/360`), fixed-width/packed-decimal layouts (`COMP-3`), or error handling. **CodeVouch** solves this **Verification & Trust Bottleneck**.

---

## 2. Official PS-01 Requirements, Language Policy & Scope Guardrails
1. **One Working Workflow:** Real, public, permissively licensed legacy-style modules (never proprietary/client code). Bottleneck substantiated with a timed manual verification data point (`n=1`, honestly labelled).
2. **Gemini Inside the Product:** Uses Google's `google-genai` SDK with per-feature pinned model IDs checked in Google AI Studio (`GEMINI_MODEL_STAGE1`, `GEMINI_MODEL_STAGE3`, `GEMINI_MODEL_REPAIR`, `GEMINI_TEMPERATURE=0`, `GEMINI_SEED`) and a one-line switch to **Vertex AI** (`asia-south1` for India data residency).
3. **Executable Checks & Source Traceability:** Every extracted rule, test, and translated Java unit maps to exact `1-based` physical legacy lines—verified statically and dynamically via COBOL runtime traces.
4. **Per-Change Human Review Gate:** Engineers inspect each individual change unit alongside its evidence and **Accept**, **Edit** (invalidates old evidence and triggers re-verification automatically), or **Reject** (accepting unverified output requires a typed reason).
5. **Fair Baseline Ladder (`B0 / B1 / B2`) & Honest Reporting:** Compares **B0** (one-shot prompt + copybooks) → **B1** (same retry budget, compiler errors fed back only) → **B2** (CodeVouch) across `N=5` runs per arm on identical inputs, reporting **all** runs (including failures, retries, and rollbacks), wall time, tokens, **list-price-equivalent cost**, and an offline `--replay` mode.

### Disciplined Language & Banned-Words Policy (CI-Enforced)
- **Use:** *"Evidence chain"*, *"Observed parity on N inputs (M held-out)"*, *"Bounded repair loop (max 3 attempts per issue)"*, *"Revert to last passing snapshot"*.
- **Banned everywhere (UI, README, docs):** `certif*`, `guarantee*`, `proven equivalent`, `proves equivalence` (case-insensitive).

### Out-of-Scope List (Do Not Build or Propose)
- Multi-tenancy, CTO security dashboards, RBAC/ticketed access requests, Spring Boot rewrite, Kafka, user authentication, or modifying legacy COBOL files to "fix" bugs.
- **Stage 5 (Service Decomposition)** is cut from the build and placed in `reports/Enterprise_Pilot_Plan.md`. **Stage 4 (`pagila`)** is strictly a conditional stretch goal *only* after Stages 1–3 are 100% green and benchmarked.

---

## 3. Unified 3-Stage Evidence Chain
- **Primary User:** Enterprise Modernization Engineer (supported by Business Analysts, QA Leads, Security Reviewers).
- **One Headline Measurable Outcome:** **Held-out record-level parity of human-accepted Java translations vs. B0/B1 baselines**, reported alongside time, tokens, and list-price cost per module.

1. **Stage 1 — Understand (Business-Rule Extraction):** Extracts rules from **executable COBOL statements** (treating comments as claims to verify, never as ground truth), linked to exact lines + risk flags. Evaluated by **Precision & Recall** against hand-labelled ground truth.
2. **Stage 2 — Validate & Lock In Behaviour (Rule-Validated Characterization Tests):** Generates inputs (Gemini + deterministic `PIC` boundary generator) split into **Repair Set** and **Held-Out Set**. Gemini *predicts* expected outputs from Stage 1 rules; unmodified COBOL runs in Docker (`sandbox-cobol`). Mismatches expose wrong rules or hidden quirks. Strengthened with **Mutation Testing** (hand-seeded COBOL mutants + Java PIT) reporting **Mutation Kill Rate** and COBOL **statement/paragraph coverage** (`-ftrace`).
3. **Stage 3 — Translate & Compare (COBOL → Java `BigDecimal`):** Translates COBOL into Java (`RoundingMode.HALF_UP` for `ROUNDED`, `RoundingMode.DOWN` for truncation), runs both in isolated sandboxes on the same `case.json` fixture, runs a copybook-aware semantic diff, applies bounded repair (max 3 attempts on **Repair Set only**; reverts on regression), and scores final parity on the **Held-Out Set**.

---

## 4. Repo Facts & COBOL Landmines (`samples/cobol-banking-masterclass/`)
Pinned from `brookejlacey/cobol-banking-masterclass` (MIT License):
- **R1 — Flattened Sample Layout:** Files in `samples/cobol-banking-masterclass/` are flattened (no `src/` or `copybooks/` subfolders). Sandboxes compile directly with explicit `-I` flags and **never** invoke the upstream `Makefile`.
- **R2 — Indexed `COMP-3` Input (`INTCALC.cbl:36-41`, `ACCTREC.cpy:78-88`):** `INTCALC` reads an indexed binary file (`ACCTMAST.DAT`) with `COMP-3` packed decimals. Java cannot read `ACCTMAST.DAT`, so both use a canonical `case.json` fixture (`C2`). Bhuvan's COBOL loader harness builds `ACCTMAST.DAT` from `case.json`; Java reads `case.json` directly.
- **R3 — Hidden System Clock (`INTCALC.cbl:266, 545`):** `INTCALC` reads `FUNCTION CURRENT-DATE` as the interest end date. Without pinning, outputs change every day. Every `case.json` carries `as_of_date`, pinned via GnuCOBOL's runtime date override (`AS_OF_DATE` env var—verified against installed version) and Java's `java.time.Clock`.
- **R4 — Comment vs. Code Contradiction (`INTCALC.cbl:355-357` — Hero Demo):** The comment claims *"banker's rounding (half to even)"*, whereas bare COBOL `ROUNDED` normally rounds **half away from zero**. Verify `.xx5` empirically, label ground truth from **code (not comments)**, never edit the legacy COBOL, and showcase Stage 2 catching this contradiction.
- **R5 — Multiple Output Channels:** `INTCALC` writes to stdout, `2000-DEMONSTRATE-CONVENTIONS`, and `INTEREST.RPT`. Parity checks compare only declared channels (`C3`).
- **R6 — `VALENGN.cbl:124-144` (Walking Skeleton):** Pure callable subprogram (`LINKAGE SECTION`: `X(4)`, `X(80)`, `X(1)`, `X(4)`, `X(80)`); `FULL` path `DISPLAY`s to stdout (`:445`). Driven by a thin COBOL harness; zero modification to `VALENGN.cbl`.
- **R7 — Eval Outputs & `.gitignore`:** `.gitignore` ignores `*.log` and `*.jar`. All eval run logs go to `reports/runs/<run_id>.jsonl` (never `.log`). Jars are downloaded with checksums inside Dockerfiles.

---

## 5. Cross-Team Contracts Appendix (`C1–C16`)
**Single Source of Truth:** Manvil owns `backend/core/contracts.py` (Pydantic). Other backend modules **import** it; Swarna **generates** TypeScript types from `/openapi.json` (`openapi-typescript`). **Never** invent or retype a contract.

- **C1 · Sandbox Runner HTTP API (`POST http://sandbox-cobol:9001/run`, `sandbox-java:9002/run`):**
  - Request: `{ "job_id": "uuid", "kind": "compile|run|mutate", "workdir_files": {"rel/path": "base64"}, "entrypoint": "INTCALC", "args": [], "env": {"AS_OF_DATE": "YYYYMMDD"}, "timeout_s": 15, "collect": ["stdout", "stderr", "INTEREST.RPT", "trace"] }`
  - Response `200`: `{ "job_id": "...", "status": "ok|compile_error|runtime_error|timeout|oom", "exit_code": 0, "duration_ms": 812, "outputs": {"stdout": "base64", "INTEREST.RPT": "base64", "trace": "base64"}, "truncated": false }`
  - Timeouts: `compile = 60s`, `run = 15s`, `mutate = 120s`. Never mount `/var/run/docker.sock`.
- **C2 · Canonical Fixture (`fixtures/<MODULE>/<case_id>/case.json`):**
  - `{ "case_id": "INTCALC-0007", "module": "INTCALC", "split": "repair|heldout", "as_of_date": "YYYYMMDD", "origin": "gemini|boundary|manual", "inputs": { "accounts": [ { "ACCT-NUMBER": "...", "ACCT-CURRENT-BAL": "12345.67" } ] } }`
  - Money = **decimal strings** (never floats); field names = exact copybook names. `VALENGN` uses `{ "function_code": "VDAT", "input_data": "<80 chars>" }`.
- **C3 · Parity Result & Diff Schema:**
  - `{ "case_id": "...", "channel": "INTEREST.RPT|stdout|linkage", "verdict": "match|mismatch|legacy_error|candidate_error", "diffs": [ { "record": 47, "field": "INT-AMT", "pic": "S9(13)V99", "legacy": "10.50", "candidate": "10.49", "kind": "rounding|truncation|sign|date|whitespace|other", "legacy_source": {"file": "INTCALC.cbl", "line": 571} } ] }`
  - Each module declares its compared channels and whitespace normalization rules.
- **C4 · Line Numbers & Trace Convention:**
  - `{ "file": "INTCALC.cbl", "line": 571 }` uses **1-based physical lines** in the pinned file (copybook lines point to the `.cpy` file). Normalized trace: `trace.jsonl` (`{seq, program, paragraph, file, line}`), keeping raw GnuCOBOL trace as evidence.
- **C5 · ID Conventions (Backend-Minted Only):** `R-<MODULE>-NNN`, `T-<MODULE>-NNNN`, `C-<run>-NNN`, `M-<MODULE>-NNN`, Runs = UUID. Gemini never mints IDs.
- **C6 · Ground-Truth Schema & Matching Rule:**
  - `{ "rule_id": "GT-INTCALC-012", "module": "INTCALC", "statement": "...", "lines": [{"file":"INTCALC.cbl","start":520,"end":536}], "category": "rounding|daycount|validation|tiering|status|io", "labeled_by": ["Suhas","Swarna"], "agreed": true, "notes": "..." }`
  - **Matching rule:** Extracted rule is a True Positive iff its line range overlaps the ground-truth lines **and** a human adjudicator marks it semantically equivalent (logged).
- **C7 · DB Migrations Ownership:** Suhas owns **Alembic** (single head in `backend/audit/migrations/`). `pagila_sandbox` is never migrated by the app.
- **C8 · Audit Hash Canonicalization:** `hash = sha256(prev_hash + canonical_json(event))` (sorted keys, no whitespace, UTF-8, decimals as strings) via one shared `append_event()` function.
- **C9 · Shared Enums & Error Envelope:** State machine: `proposed -> checked -> accepted | edited -> rechecked | rejected`. Error envelope: `{ "error": { "code": "...", "message": "...", "retryable": true, "attempt": 3 } }`.
- **C10 · CORS & Dual Base URLs:** `CORS_ORIGINS=http://localhost:3000`, `NEXT_PUBLIC_API_URL=http://localhost:8000` (browser), `API_INTERNAL_URL=http://backend:8000` (Next.js SSR).
- **C11 · `/dev-ui` Boundary:** `backend/core/dev_ui.html` calls only public REST APIs, has zero business logic, and returns `404` when `APP_ENV=demo` (served only in `APP_ENV=dev`). Never shown to judges.
- **C12 · Fault Injection:** Controlled by both `CODEVOUCH_FAULT` env default and per-request header `X-CodeVouch-Fault: 429x3|503x1|timeout|bad_json|prompt_injection` (honoured only in `APP_ENV=dev|demo`).
- **C13 · Shared Gemini Client:** `B0`, `B1`, and `B2` must all call `gemini_client` with the same temperature, seed, token ledger, and retry handler.
- **C14 · Mutation Testing Runtime:** PIT CLI jars baked into `sandbox-java` (`kind: "mutate"`, `timeout_s: 120`). COBOL mutants stored as `eval/mutants/<MODULE>/M-*.patch` and applied only to temporary copies.
- **C15 · Held-Out Isolation:** Deterministic split saved in `fixtures/<MODULE>/split.json`. Repair loop asserts `split == "repair"` in code (tested).
- **C16 · Java Packaging:** Package `com.codevouch.gen.<module>`, class `<Module>Translation`, `main(String[] args)` taking `args[0] = case.json` and `args[1] = outdir`, writing the same channel filenames as COBOL using `java.time.Clock` from `as_of_date`.

---

## 6. Shared Ownership, CI & Synchronized 4-Phase Plan

### Shared-File Ownership & Contract Change Protocol
- `backend/core/contracts.py` & `/openapi.json`: **Manvil**
- `backend/audit/migrations/` & `eval/`: **Suhas**
- `backend/sandboxes/` & `fixtures/`: **Bhuvan**
- `frontend/` (incl. generated TS types): **Swarna**
- **Contract Change Protocol:** Output `CONTRACT QUESTION for Manvil: ...` → Manvil decides → Manvil merges a contracts PR *first* → teammates rebase.
- **CI Checks (GitHub Actions):** Banned-word grep, `samples/` SHA-256 integrity check, secret scan, OpenAPI drift check, and `pytest`.

### 4 Equal Synchronized Phases (Zero Dates, Testable Exit Criteria)
1. **Phase 1 — Foundation & Hardened Skeleton:** `contracts.py`, `docker-compose.yml`, hardened `sandbox-cobol`/`sandbox-java` runners, `/dev-ui`, Audit DB + Alembic + SHA-256 log, `X-CodeVouch-Fault`, `eval/PROTOCOL.md`, Next.js + Monaco (`ssr: false`) + generated TS types. **Exit:** `docker compose up` healthy; `VALENGN` runs in `sandbox-cobol` via `case.json`; `/dev-ui` and `next build` pass.
2. **Phase 2 — Walking Skeleton (`VALENGN.cbl`):** Stages 1→2→3 end-to-end on `VALENGN`, copybook parser, semantic diff, per-change review (`edit` re-verifies), `B0`/`B1` baselines, and co-labelled `VALENGN` ground truth. **Exit:** Complete `VALENGN` run with real evidence and review state updates in UI.
3. **Phase 3 — Hero Demo (`INTCALC.cbl`) & Proof Depth:** Bounded repair loop (max 3 retries on repair set), prompt-injection guard, `AS_OF_DATE` clock pinning, `.xx5` rounding verification, held-out split, runtime `trace.jsonl` → `file:line` mapper, PIT + COBOL mutation testing, `--replay` mode, Risk Cards, clickable highlights, and `INTCALC` ground truth. **Exit:** `INTCALC` catches comment-vs-code rounding mismatch, maps divergent field to line, and `--replay` works offline.
4. **Phase 4 — Benchmarks, Polish & Freeze:** `N=5` scored runs (`B0`/`B1`/`B2`) logged to `reports/runs/*.jsonl` & `eval/RESULTS.md`, `Enterprise_Pilot_Plan.md` (`aws-samples/carddemo`), `README.md`, Baseline Showdown UI, labelled backup video, and fresh-clone verification (optional Stage 4 `pagila` stretch *only* if Stages 1–3 are 100% green). **Exit:** Fresh `git clone` passes `--replay` and full live demo with zero manual fixes.
