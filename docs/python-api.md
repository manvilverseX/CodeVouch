# Python API Reference

All public symbols are exported directly from `codevouch`.

## Offline Comparison (`compare_outputs`)

```python
from codevouch import compare_outputs, render_report

res = compare_outputs(
    expected={"C1": {"interest": "0.01"}},
    actual={"C1": {"interest": "0.00"}},
    policy="strict-v2",
)
assert not res.passed
print(res.summary.label)
print(render_report(res, "markdown"))
```

## Program Pair Verification (`verify`)

```python
from codevouch import verify

# Mode A: offline recorded outputs (default)
res = verify(
    original="examples/rounding-half-up-vs-bankers/original.cbl",
    translated="examples/rounding-half-up-vs-bankers/Correct.java",
    expected_outputs="examples/rounding-half-up-vs-bankers/expected.json",
    actual_outputs="examples/rounding-half-up-vs-bankers/actual_correct.json",
)

# Mode B: isolated Docker sandbox compilation & execution (requires Docker sandbox images; never runs on host)
# res = verify(
#     original="examples/rounding-half-up-vs-bankers/original.cbl",
#     translated="examples/rounding-half-up-vs-bankers/Correct.java",
#     test_cases="examples/rounding-half-up-vs-bankers/cases.json",
#     mode="sandbox",
# )
```

## Config-Driven Verification (`verify_from_config`)

```python
from codevouch import verify_from_config

res = verify_from_config("examples/invoice-totals/codevouch-percent.yaml", policy_override="legacy-v1")
assert res.passed
```

## Core Models

- `VerificationResult` — Top-level object (`summary`, `cases`, `policy`, `source_hashes`, `input_hashes`, `limitations`, `environment`, `passed`, `exit_code`).
- `VerificationSummary` — Honest counts (`matched`, `value_mismatches`, `missing_fields`, `extra_fields`, `format_mismatches`, `compilation_errors`, `execution_errors`, `timeouts`, `unsupported`, `inconclusive`, `agreement_pct`, `verdict`, `exit_code`).
- `ComparisonPolicy` — Declarative policy model (`strict-v2`, `decimal-normalized`, `legacy-v1`).
- `FieldDifference` — Record/field mismatch with optional `SourceReference` (`verified`, `heuristic`, `unmapped`).
