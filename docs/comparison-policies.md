# Comparison Policies

CodeVouch uses exact `decimal.Decimal` comparison (never binary `float`) and never silently discards a difference unless explicitly configured by policy.

## Built-In Named Policies

| Policy | Version | Numeric Mode | Whitespace | `%` Symbol | Negative Zero | Leading/Trailing Zeros | Intended Use |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **`strict-v2`** *(default)* | `2.0` | `exact` | `preserve` | `strict` | Distinct (`FORMAT_MISMATCH`) | Preserved | New evaluations, custom programs, CI gates |
| **`decimal-normalized`** | `2.0` | `decimal-normalized` | `trailing` | `strict` | Equal | Ignored | Comparing formatted reports where value equality matters, while still flagging `%` |
| **`legacy-v1`** | `1.0` | `decimal-normalized` | `trailing` | `ignore` | Equal | Ignored | Historical C3 compatibility (`INTEREST.RPT` `%` filler quirk) |

## Outcome Classifications (`ComparisonStatus`)

- `MATCH` — Outputs agreed under the active policy.
- `VALUE_MISMATCH` — Semantic value differs (includes explicit notes for sign inversion and off-by-`0.01` rounding discrepancies).
- `MISSING_FIELD` — Key, record, or output line present in expected output but missing in actual output.
- `EXTRA_FIELD` — Unexpected key, record, or output line present in actual output.
- `FORMAT_MISMATCH` — Whitespace, `%` symbol, signed zero, leading/trailing zero width, record width, or date format differs.
- `COMPILATION_ERROR` — Source failed to compile in Mode B.
- `EXECUTION_ERROR` — Runtime non-zero exit or infrastructure failure.
- `TIMEOUT` — Execution exceeded `timeout_s` or `compile_timeout_s`.
- `UNSUPPORTED` — Unsupported language, dialect, or runner mode.
- `INCONCLUSIVE` — Missing both expected and actual outputs (never reported as `PASS`).

## Note on the Historical `%` Quirk

In `backend/sandboxes/semantic_diff.py`, GnuCOBOL blanks the `%` filler column in `INTCALC` reports, so historical `legacy-v1` ignored `%` after a numeric rate. `strict-v2` intentionally reports that difference as `FORMAT_MISMATCH` while `legacy-v1` preserves historical benchmark reproducibility.
