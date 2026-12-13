# Earlier benchmark suites

Two suites ran before the current one, which is summarised in the [README](../README.md#benchmark) and
in [`eval/RESULTS_FINAL_REMEDIATION.md`](../eval/RESULTS_FINAL_REMEDIATION.md). They are kept because no
run is dropped (`eval/PROTOCOL.md`, section 5). The prompts and the code changed between suites, so
compare arms inside one suite, not across suites.

## Post-Remediation Results (`30 of 30` scored runs, [`eval/RESULTS_REMEDIATION.md`](../eval/RESULTS_REMEDIATION.md))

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
- **One timed product run (`n=1`).** This times CodeVouch itself. It is not a manual verification time. Live post-remediation `VALENGN` UI/API run (`508032a3-d4a3-4d59-885d-b16e4dfabcfd`) completed all 3 stages + bounded repair in `80.01s` (`8/9` parity, `2/2` held-out, C4 trace pointer `VALENGN.cbl:445`), and querying changes/audit + submitting human review took `0.064s`.

## Historical Pre-Remediation Snapshot (`30 of 30` scored runs, [`eval/RESULTS.md`](../eval/RESULTS.md))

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
