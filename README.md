# CodeVouch

**CodeVouch** is an evidence-driven legacy COBOL modernization and verification platform powered by Gemini (`google-genai`, with a one-line switch to Vertex AI `asia-south1`). Built for **Code Red '26 · Track 1 · PS-01**.

Instead of trusting that compiled AI-generated code is correct, CodeVouch builds a traceable **3-Stage COBOL Evidence Chain** with per-change human review:

1. **Stage 1 — Understand (Business-Rule Extraction):** Extracts business rules from executable COBOL statements (treating comments as claims to verify rather than ground truth), linked to exact `1-based` legacy source lines and risk flags.
2. **Stage 2 — Validate & Lock In Behaviour (Rule-Validated Characterization Tests):** Generates test inputs (Gemini + deterministic `PIC` boundary generator) split into a **Repair Set** and a **Held-Out Set**, executes unmodified COBOL in an isolated Docker sandbox (`GnuCOBOL`), and flags mismatches between predicted and observed behaviour, backed by statement/paragraph coverage and mutation testing.
3. **Stage 3 — Translate & Compare (COBOL → Java `BigDecimal` Observed Parity):** Translates COBOL modules into Java (`BigDecimal`), executes both COBOL and Java in isolated sandboxes against identical `case.json` fixtures, runs a copybook-aware semantic diff, applies a bounded repair loop (max 3 attempts per issue on the Repair Set only, reverting on regression), and measures **observed parity on the Held-Out Set**.

## Key Capabilities

- **Per-Change Human Review Gate:** Reviewers inspect each change unit alongside its evidence chain and **Accept**, **Edit** (automatically invalidating stale evidence and triggering re-verification), or **Reject** (accepting unverified output requires a typed reason).
- **Fair Baseline Ladder (`B0 / B1 / B2`):** Benchmarks **B0** (one-shot prompt + copybooks), **B1** (same retry budget with compiler errors fed back only), and **B2** (CodeVouch) across `N=5` runs per arm on identical inputs, reporting all runs (including failures, retries, and rollbacks), wall time, tokens, and list-price-equivalent cost.

## Documentation & Samples

- [Project Master Plan](docs/CodeVouch_Project_Master_Plan.md) — Single source of truth for architecture, contracts (`C1–C16`), and scope.
- [Sample Benchmark Licenses](samples/LICENSES.md) — Public open-source benchmark repositories and their licenses.
