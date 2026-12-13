# CodeVouch

**CodeVouch** is an evidence-driven legacy COBOL modernization and verification platform powered by Gemini (`google-genai`, with a one-line switch to Vertex AI in `asia-south1`). Built for **Code Red '26 · Track 1 · PS-01**.

Instead of assuming compiled AI-generated code is correct, CodeVouch builds a traceable **3-Stage COBOL Evidence Chain** and reports **observed parity on N inputs (M held-out)** with a per-change human review gate:

## 3-Stage COBOL Evidence Chain

1. **Stage 1 — Understand (Business-Rule Extraction):** Extracts concise business rules from executable COBOL statements (treating comments strictly as claims to verify, never ground truth), maps each rule to exact `1-based` physical legacy source lines, flags comment-vs-code contradictions, and wraps legacy inputs in `<UNTRUSTED_LEGACY_CODE>` prompt-injection delimiters.
2. **Stage 2 — Validate & Lock In Behaviour:** Splits test fixtures into **Repair (`split == "repair"`)** and **Held-Out (`split == "heldout"`)** sets, runs unmodified COBOL in an isolated Docker sandbox, and strengthens coverage with mutation testing.
3. **Stage 3 — Translate & Compare (COBOL → Java `BigDecimal`):** Translates COBOL modules into Java (`java.math.BigDecimal` + `java.time.Clock` pinned from `as_of_date`), executes both COBOL and Java in isolated sandboxes on identical `case.json` fixtures, runs a copybook-aware semantic diff, and applies a **bounded repair loop (max 3 attempts per issue on the Repair Set only, reverting to the last passing snapshot on regression)**.
4. **Per-Change Human Review Gate:** Reviewers inspect each change unit alongside its evidence chain and **Accept**, **Edit** (automatically invalidating stale evidence and re-verifying against the sandboxes), or **Reject** (accepting unverified output requires a typed reason).

## Architecture & Service Map

| Service | Stack / Role | Port | Network |
| :--- | :--- | :---: | :--- |
| `frontend` | Next.js + Monaco (`ssr: false`) | `3000` | `app-net` |
| `backend` | FastAPI + `google-genai` | `8000` | `app-net`, `sandbox-net` |
| `db` | PostgreSQL 16 + Alembic SHA-256 audit log | `5432` | `app-net` |
| `sandbox-cobol` | GnuCOBOL runner (`read_only`, `512m`, `128` pids) | `9001` | `sandbox-net` (internal) |
| `sandbox-java` | OpenJDK + JUnit/JaCoCo/PIT (`read_only`, `512m`, `128` pids) | `9002` | `sandbox-net` (internal) |

- `sandbox-net` is an internal Docker bridge network with **zero `/var/run/docker.sock` mounts** anywhere.

## Quickstart Setup

1. **Configure environment:**
   ```bash
   cp .env.example .env
   # Set GEMINI_API_KEY in .env (never commit .env)
   ```
2. **Start services:**
   ```bash
   docker compose up --build -d
   # Or with the full profile (once frontend/Dockerfile is present):
   docker compose --profile full up --build -d
   ```
3. **Run Alembic audit DB migrations:**
   ```bash
   docker compose exec -T backend alembic -c backend/audit/alembic.ini upgrade head
   ```
4. **Run tests and CI guardrails:**
   ```bash
   pytest -v
   python eval/ci_checks.py
   ```

## Pinned Sample Repositories & Licenses

| Rank | Repository | URL | License | Pinned Upstream Commit / Role |
| :--- | :--- | :--- | :--- | :--- |
| #1 | `brookejlacey/cobol-banking-masterclass` | https://github.com/brookejlacey/cobol-banking-masterclass | MIT License | `bb4b386454bfca0335889f2047b0c6c7bbde6abb` — Primary COBOL benchmark corpus flattened under `samples/cobol-banking-masterclass/` (`VALENGN.cbl`, `INTCALC.cbl`, copybooks); read-only and SHA-256 verified in CI |
| #2 | `devrimgunduz/pagila` | https://github.com/devrimgunduz/pagila | PostgreSQL License | Conditional stretch database schema corpus (`pagila_sandbox`, never migrated by app `C7`) |
| #3 | `spring-projects/spring-petclinic` | https://github.com/spring-projects/spring-petclinic | Apache License 2.0 | Supplementary open-source Java reference corpus |
| #4 | `aws-samples/aws-mainframe-modernization-carddemo` | https://github.com/aws-samples/aws-mainframe-modernization-carddemo | Apache License 2.0 | Reference enterprise mainframe benchmark (`CBACT04C` batch interest/VSAM/JCL) scoped in `reports/Enterprise_Pilot_Plan.md` |

## Pinned Gemini Models & FinOps

| Env Variable | Default | Purpose |
| :--- | :--- | :--- |
| `GEMINI_PROVIDER` | `gemini_api` | `gemini_api` or one-line switch to `vertex_ai` |
| `VERTEX_PROJECT_ID` | *(empty)* | GCP project ID when `GEMINI_PROVIDER=vertex_ai` |
| `VERTEX_LOCATION` | `asia-south1` | Vertex AI region for India data residency |
| `GEMINI_MODEL_STAGE1` | `gemini-2.5-flash` | Stage 1 business-rule extraction |
| `GEMINI_MODEL_STAGE3` | `gemini-2.5-flash` | Stage 3 COBOL → Java translation |
| `GEMINI_MODEL_REPAIR` | `gemini-2.5-flash` | Bounded repair loop |
| `GEMINI_TEMPERATURE` | `0` | Deterministic sampling |
| `GEMINI_SEED` | `42` | Deterministic seed |

- **Prompt-Hash Caching & Cost Ledger:** Every call hashes `(feature, model, temperature, seed, prompt)` with SHA-256 and records prompt/completion tokens plus list-price-equivalent USD cost (`eval/pricing.json`, `Decimal` strings) in `TokenLedgerEntry`.
- **Vertex AI Switch (`asia-south1`):** Set `GEMINI_PROVIDER=vertex_ai`, `VERTEX_PROJECT_ID=<your-gcp-project-id>`, `VERTEX_LOCATION=asia-south1`, and configure Application Default Credentials (`GOOGLE_APPLICATION_CREDENTIALS` or `gcloud auth application-default login`). Leaving `VERTEX_PROJECT_ID` empty raises a fail-closed `VERTEX_PROJECT_MISSING` error.

## Benchmarks

All results below are measured from live Gemini + isolated Docker sandbox executions and are reproducible offline via `--replay`. Prior snapshots ([`eval/RESULTS.md`](eval/RESULTS.md), [`eval/RESULTS_REMEDIATION.md`](eval/RESULTS_REMEDIATION.md)) are preserved untouched alongside the latest verification run:

### Final Verification Suite (`30 of 30` scored runs, [`eval/RESULTS_FINAL_REMEDIATION.md`](eval/RESULTS_FINAL_REMEDIATION.md))

Reproducible offline via `python -m eval.run_benchmark --replay --runs-dir reports/runs/final_remediation`:

| Arm Module | Runs | Compiled / Ran | Held-Out Matched (med/min/max) | Prompt Tokens (med) | Completion Tokens (med) | List-Price Cost USD (med) | Wall Time ms (med) | Retries (med) | Rollbacks (med) |
|---|---:|---:|---|---:|---:|---:|---:|---:|---:|
| `B0 INTCALC` | 5 | 0 / 5 | `0/0/0 of 3` | 12,203 | 8,024 | $0.023721 | 22,694 | 0 | 0 |
| `B1 INTCALC` | 5 | 5 / 5 | `2/2/2 of 3` | 54,973 | 23,182 | $0.074439 | 76,988 | 2 | 0 |
| `B2 INTCALC` | 5 | 5 / 5 | `3/0/3 of 3` | 78,281 | 22,172 | $0.078893 | 73,247 | 1 | 0 |
| `B0 VALENGN` | 5 | 5 / 5 | `1/1/1 of 2` | 7,535 | 3,857 | $0.011903 | 20,532 | 0 | 0 |
| `B1 VALENGN` | 5 | 5 / 5 | `1/1/1 of 2` | 7,535 | 3,857 | $0.011903 | 26,503 | 0 | 0 |
| `B2 VALENGN` | 5 | 5 / 5 | `2/2/2 of 2` | 33,090 | 8,096 | $0.030168 | 37,133 | 0 | 0 |

- **Final Suite Totals (`30` runs):** `1,103,954` prompt tokens, `373,734` completion tokens, **$1.265524** list-price-equivalent USD.
- **Dual-Module Mutation Testing (`reports/runs/final_remediation/`):**
  - `fin-mutation-intcalc` (`INTCALC`): `18/18` COBOL mutants killed (`1.0000`, `0` invalid); **`93/216` Java PIT mutants killed (`0.4306`)**.
  - `fin-mutation-valengn` (`VALENGN`): `10/10` COBOL mutants killed (`1.0000`, `0` invalid); **`66/112` Java PIT mutants killed (`0.5893`, `0` execution errors)**.
- **Honest Final Suite Notes:**
  - `B2 VALENGN` resolved `VALENGN-0008` and achieved `0` repair retries, `7/7` repair parity, and `2/2` held-out parity across all `5/5` runs.
  - `B2 INTCALC` resolved `INTCALC-0006` and achieved `7/7` repair + `3/3` held-out parity on `4/5` runs (`fin-intcalc-B2-1..3,5` in `1–3` retries), while `fin-intcalc-B2-4` exhausted `3` retries (`repair_escalated`, `0/3` held-out).
  - `B0 INTCALC` failed initial compilation (`5/5`, line `169`), while `B1 INTCALC` recovered compilation in `2` retries (`2/2/2 of 3` held-out).

### Post-Remediation Results (`30 of 30` scored runs, [`eval/RESULTS_REMEDIATION.md`](eval/RESULTS_REMEDIATION.md))

Reproducible offline via `python -m eval.run_benchmark --replay --runs-dir reports/runs/remediation`:

| Arm Module | Runs | Compiled / Ran | Held-Out Matched (med/min/max) | Prompt Tokens (med) | Completion Tokens (med) | List-Price Cost USD (med) | Wall Time ms (med) | Retries (med) | Rollbacks (med) |
|---|---:|---:|---|---:|---:|---:|---:|---:|---:|
| `B0 INTCALC` | 5 | 0 / 5 | `0/0/0 of 3` | 12,045 | 8,576 | $0.025054 | 20,499 | 0 | 0 |
| `B1 INTCALC` | 5 | 5 / 5 | `0/0/0 of 3` | 32,704 | 17,002 | $0.052316 | 41,742 | 1 | 0 |
| `B2 INTCALC` | 5 | 5 / 5 | `3/3/3 of 3` | 145,581 | 41,578 | $0.147620 | 117,927 | 3 | 1 |
| `B0 VALENGN` | 5 | 5 / 5 | `1/1/1 of 2` | 7,377 | 4,833 | $0.014296 | 14,889 | 0 | 0 |
| `B1 VALENGN` | 5 | 5 / 5 | `1/1/1 of 2` | 7,377 | 4,833 | $0.014296 | 14,836 | 0 | 0 |
| `B2 VALENGN` | 5 | 5 / 5 | `2/2/2 of 2` | 93,815 | 23,666 | $0.087309 | 53,947 | 3 | 0 |

- **Total Post-Remediation Usage (30 runs):** `1,494,634` prompt tokens, `502,207` completion tokens, **$1.703913** list-price-equivalent USD.
- **Stage 2 `-ftraceall` Physical Coverage (`rem-*-B2-1`):** `VALENGN` achieved `46.71%` statement / `100%` paragraph coverage (`6/7` prediction match); `INTCALC` achieved `72.03%` statement / `100%` paragraph coverage (`0/7` exact ASCII-column prediction match, with live COBOL outputs supplying exact ground truth for Stage 3).
- **Mutation Testing (`reports/runs/remediation/`):**
  - `rem-mutation-intcalc` (`INTCALC`): `18/18` COBOL mutants killed (`1.0000` kill rate, `0` invalid); **`105/240` Java PIT mutants killed (`0.4375` kill rate)**.
  - `rem-mutation-valengn` (`VALENGN`): `10/10` COBOL mutants killed (`1.0000` kill rate, `0` invalid).
- **Honest Failure Notes (Post-Remediation):**
  - `B0 INTCALC` failed Java compilation (`5/5`, incompatible types `List<Object>`), while `B1 INTCALC` compiled after 1 retry (`5/5`) yet scored `0/3` held-out parity (`0/3` across all 5 runs).
  - `B2 INTCALC` achieved `3/3` held-out parity on all 5 runs (triggering `1` regression rollback per run) and stopped at `repair_escalated` due to a remaining 12-digit currency overflow case (`INTCALC-0006`) on the repair split.
  - `B2 VALENGN` achieved `2/2` held-out parity on all 5 runs (`B0`/`B1` scored `1/2`), stopping at `repair_escalated` on one repair case (`VALENGN-0008`, `DISPLAY` trailing vs leading padding at `VALENGN.cbl:445`).
- **Single-Engineer Timed Reference (`n=1`, explicitly non-statistical):** Live post-remediation `VALENGN` UI/API run (`508032a3-d4a3-4d59-885d-b16e4dfabcfd`) completed all 3 stages + bounded repair in `80.01s` (`8/9` parity, `2/2` held-out, C4 trace pointer `VALENGN.cbl:445`), and querying changes/audit + submitting human review took `0.064s`.

### Historical Pre-Remediation Snapshot (`30 of 30` scored runs, [`eval/RESULTS.md`](eval/RESULTS.md))

Preserved unmodified for historical comparison (reproducible offline via `python -m eval.run_benchmark --replay`):

| Arm Module | Runs | Compiled / Ran | Held-Out Matched (med/min/max) | Prompt Tokens (med) | Completion Tokens (med) | List-Price Cost USD (med) | Wall Time ms (med) | Retries (med) |
|---|---:|---:|---|---:|---:|---:|---:|---:|
| `B0 INTCALC` | 5 | 5 / 5 | `0/0/0 of 3` | 11,187 | 5,447 | $0.016974 | 22,123 | 0 |
| `B1 INTCALC` | 5 | 5 / 5 | `0/0/0 of 3` | 11,187 | 5,447 | $0.016974 | 22,547 | 0 |
| `B2 INTCALC` | 5 | 0 / 5 | `0/0/0 of 3` | 90,642 | 24,122 | $0.087498 | 61,415 | 3 |
| `B0 VALENGN` | 5 | 0 / 5 | `0/0/0 of 2` | 6,518 | 3,372 | $0.010385 | 15,014 | 0 |
| `B1 VALENGN` | 5 | 5 / 5 | `0/0/0 of 2` | 26,988 | 10,359 | $0.033994 | 51,399 | 2 |
| `B2 VALENGN` | 5 | 5 / 5 | `0/0/0 of 2` | 62,902 | 17,571 | $0.062798 | 97,547 | 3 |

- **Historical Totals (30 runs):** `1,037,183` prompt tokens, `326,378` completion tokens, **$1.127106** USD; `mutation-intcalc-001` killed `18/18` COBOL mutants (`1.0000`).

## Documentation

- [Project Master Plan](docs/CodeVouch_Project_Master_Plan.md)
- [Evaluation Protocol](eval/PROTOCOL.md)
- [Final Remediation Benchmark Results](eval/RESULTS_FINAL_REMEDIATION.md)
- [Remediation Benchmark Results](eval/RESULTS_REMEDIATION.md)
- [Sample Licenses](samples/LICENSES.md)
