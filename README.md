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

## Benchmarks

Measured across **30 scored live runs** (`N=5` runs × 3 arms `B0`/`B1`/`B2` × 2 modules `VALENGN`/`INTCALC`; full manifest in [`eval/RESULTS.md`](eval/RESULTS.md), reproducible offline via `python -m eval.run_benchmark --replay`):

| Arm Module | Runs | Compiled / Ran | Held-Out Matched (med/min/max) | Prompt Tokens (med) | Completion Tokens (med) | List-Price Cost USD (med) | Wall Time ms (med) | Retries (med) |
|---|---:|---:|---|---:|---:|---:|---:|---:|
| `B0 INTCALC` | 5 | 5 / 5 | `0/0/0 of 3` | 11,187 | 5,447 | $0.016974 | 22,123 | 0 |
| `B1 INTCALC` | 5 | 5 / 5 | `0/0/0 of 3` | 11,187 | 5,447 | $0.016974 | 22,547 | 0 |
| `B2 INTCALC` | 5 | 0 / 5 | `0/0/0 of 3` | 90,642 | 24,122 | $0.087498 | 61,415 | 3 |
| `B0 VALENGN` | 5 | 0 / 5 | `0/0/0 of 2` | 6,518 | 3,372 | $0.010385 | 15,014 | 0 |
| `B1 VALENGN` | 5 | 5 / 5 | `0/0/0 of 2` | 26,988 | 10,359 | $0.033994 | 51,399 | 2 |
| `B2 VALENGN` | 5 | 5 / 5 | `0/0/0 of 2` | 62,902 | 17,571 | $0.062798 | 97,547 | 3 |

- **Total Benchmark Usage (30 runs):** `1,037,183` prompt tokens, `326,378` completion tokens, **$1.127106** list-price-equivalent USD.
- **Mutation Testing (`mutation-intcalc-001`):** `18/18` COBOL mutants killed (`1.0000` kill rate, `0` invalid); Java mutation testing (`Java Kill Rate`) remains `-` while held-out `INTCALC` parity is `0/3`.
- **Honest Failure Notes:**
  - `B0 VALENGN` failed Java compilation (`5/5`, syntax error `;` expected), whereas `B1 VALENGN` recovered compilation (`5/5`, median `2` retries).
  - `B2 VALENGN` completed compilation and exhausted `3` bounded repair attempts (`repair_escalated`, `0` rollbacks), yet still recorded `0/2` held-out parity due to remaining line-level output differences.
  - `B0` and `B1` on `INTCALC` compiled on the first pass (`0` retries) with `0/3` held-out parity (`INT-AMT` record diffs), while `B2 INTCALC` rejected candidate Java during post-repair validation (`5/5` `compile_failed`: `Missing java.time.Clock pinning`).

## Documentation

- [Project Master Plan](docs/CodeVouch_Project_Master_Plan.md)
- [Evaluation Protocol](eval/PROTOCOL.md)
- [Sample Licenses](samples/LICENSES.md)
