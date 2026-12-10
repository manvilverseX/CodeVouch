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

- *Pending Phase 4B (`eval/RESULTS.md` from `N=5` `B0`/`B1`/`B2` runs and `--replay` verification).*

## Documentation

- [Project Master Plan](docs/CodeVouch_Project_Master_Plan.md)
- [Evaluation Protocol](eval/PROTOCOL.md)
- [Sample Licenses](samples/LICENSES.md)
