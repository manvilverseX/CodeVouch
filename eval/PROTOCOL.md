# CodeVouch — Pre-Registered Evaluation Protocol (`v1.0`)

**Status:** Pre-registered prior to Phase 2–4 benchmark execution  
**Challenge:** Code Red '26 · Track 1 · PS-01 ("Verified AI Modernization of Legacy Code")  
**Repository:** `https://github.com/manvilverseX/CodeVouch`

---

## 1. Primary Evaluation Question & Headline Outcome

Can an executable **3-stage evidence chain** with copybook-aware semantic diffing and a bounded repair loop (**B2 — CodeVouch**) achieve higher **held-out record-level parity** on legacy COBOL-to-Java (`BigDecimal`) modernization than one-shot prompting (**B0**) and compiler-feedback retries (**B1**), under identical model settings and retry budgets?

- **Headline Metric:** Observed record-level parity on the frozen **Held-Out Set (`split == "heldout"`)** for human-accepted Java translations, reported alongside wall-clock duration, prompt/completion tokens, and list-price-equivalent USD cost per module.
- **Manual Verification Reference (`n=1`):** One timed manual verification session (`n=1`, explicitly labelled as a single-engineer timing reference) is recorded to substantiate the verification bottleneck on decimal rounding and date-dependent COBOL outputs.

---

## 2. Benchmark Corpus & Pinned Environment

All legacy COBOL modules and copybooks under `samples/cobol-banking-masterclass/` are pinned from `brookejlacey/cobol-banking-masterclass` (MIT License, commit `bb4b386454bfca0335889f2047b0c6c7bbde6abb`), treated as **strictly read-only**, and hash-checked in CI (`eval/samples_sha256.json`).

| Module | Role in Protocol | Compared Channels (`C3`) | Key Verification Traps |
| :--- | :--- | :--- | :--- |
| `VALENGN.cbl` | Phase 2 Walking Skeleton | `linkage`, `stdout` (`FULL` mode) | Pure callable subprogram (`LINKAGE SECTION`), fixed-width `X(80)` validation fields |
| `INTCALC.cbl` | Phase 3–4 Hero Benchmark | `INTEREST.RPT` | Indexed `COMP-3` input (`R2`), `FUNCTION CURRENT-DATE` pinned via `AS_OF_DATE` (`R3`), misleading banker's-rounding comment at lines `355–357` vs. COBOL `ROUNDED` half-away-from-zero behaviour (`R4`) |

### Deterministic Model & Client Configuration (`C13`)
- **SDK:** `google-genai` (with one-line provider switch to Vertex AI `asia-south1`).
- **Parameters:** `GEMINI_TEMPERATURE=0`, `GEMINI_SEED=42`, per-feature pinned model IDs (`GEMINI_MODEL_STAGE1`, `GEMINI_MODEL_STAGE3`, `GEMINI_MODEL_REPAIR`) priced via `eval/pricing.json`.
- **Shared Client Rule:** `B0`, `B1`, and `B2` must all call the shared `gemini_client` with identical temperature, seed, retry/backoff handler, and FinOps token ledger.

---

## 3. Fair Baseline Ladder (`B0 / B1 / B2`)

| Arm | Description | Retry Budget | Feedback Signal Allowed |
| :--- | :--- | :--- | :--- |
| **B0** | One-shot COBOL + copybooks → Java prompt matching `C16` packaging | `0` repair retries | None (single generation pass) |
| **B1** | Compiler-feedback loop matching `C16` packaging | Max `3` repair attempts | `javac` / runtime exit errors from `sandbox-java` only (no COBOL oracle outputs or semantic diffs) |
| **B2** | Full CodeVouch 3-stage evidence chain | Max `3` repair attempts per issue | Stage 1 extracted rules + Stage 2 characterization fixtures + Stage 3 copybook-aware semantic diff on **`split == "repair"` only**, reverting to last passing snapshot on regression |

---

## 4. Stage-by-Stage Metrics & Isolation Rules

### 4.1 Stage 1 — Business-Rule Extraction (`C6`)
1. **Independent Co-Labelling:** Suhas and Swarna independently label ground-truth rules (`GT-<MODULE>-NNN`) directly from **executable COBOL statements** (comments are treated as claims to verify, never ground truth).
2. **Inter-Annotator Agreement:** Pre-reconciliation agreement rate is logged before joint reconciliation produces `agreed: true` gold sets.
3. **True Positive Rule (`C6`):** An extracted rule `R-<MODULE>-NNN` counts as a True Positive iff (a) its `1-based` physical source line range overlaps the ground-truth rule's `lines` and (b) a human adjudicator logs semantic equivalence.
4. **Reported Metrics:** Precision, Recall, and F1 per module.

### 4.2 Stage 2 — Characterization & Mutation Adequacy (`C14`)
1. **Coverage:** GnuCOBOL runtime trace (`-ftrace` normalized to `trace.jsonl`) statement and paragraph coverage across generated + deterministic `PIC` boundary fixtures.
2. **COBOL Mutation Testing:** 10–20 hand-seeded COBOL mutant patches (`eval/mutants/<MODULE>/M-*.patch`) applied **only to temporary copies** inside the runner. A mutant is **killed** if at least one Stage 2 test case produces a divergent output or non-zero status relative to unmodified COBOL.
3. **Java Mutation Testing:** PIT CLI (`kind: "mutate"`, `timeout_s: 120`) executed inside `sandbox-java`.
4. **Reported Metric:** `Mutation Kill Rate = killed_mutants / total_tested_mutants`.

### 4.3 Stage 3 — Held-Out Isolation & Record-Level Parity (`C3`, `C15`)
1. **Frozen Split (`C15`):** Each module's fixture split (`repair` vs. `heldout`) is frozen in `fixtures/<MODULE>/split.json` before scored runs begin.
2. **Zero Held-Out Leakage:** The bounded repair loop asserts `case.split == "repair"` in code. `heldout` cases are evaluated strictly after translation/repair terminates.
3. **Parity Scoring:** Copybook-aware field comparison (`Decimal` strings, never floats) across declared channels (`C3`), classifying diffs by `rounding|truncation|sign|date|whitespace|other`.

---

## 5. Sample Size, Logging & Honest Reporting Policy

1. **Scored Runs:** `N = 5` independent runs per arm (`B0`, `B1`, `B2`) per benchmark module on identical fixture sets.
2. **Run Manifests (`R7`):** Every run writes structured JSON Lines to `reports/runs/<run_id>.jsonl` (never `.log`, which `.gitignore` excludes), recording commit SHA, arm, module, model IDs, prompt/completion tokens, list-price-equivalent USD cost, wall time (`ms`), retry count, rollback count, and per-case verdicts.
3. **No Cherry-Picking:** `eval/RESULTS.md` reports **median, min, and max** across all `N = 5` runs per arm, including every compile failure, runtime error, retry exhaustion, and snapshot rollback.
4. **Offline Reproducibility:** `python eval/run_benchmark.py --replay` recomputes all summary tables in `eval/RESULTS.md` offline from committed run artifacts and prompt caches with zero external network calls or API keys.
5. **Disciplined Terminology:** All reports, UI views, and docs strictly report *observed parity on N inputs (M held-out)*, *evidence chain*, *bounded repair loop (max 3 attempts per issue)*, and *revert to last passing snapshot*.
