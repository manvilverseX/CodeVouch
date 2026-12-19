# Example 1: Rounding — Half-Up (`ROUNDED`) vs Banker's (`HALF_EVEN`)

In `INTCALC.cbl`, a comment claims banker's rounding while executable `COMPUTE ... ROUNDED`
actually rounds half away from zero (`HALF_UP`). On exact interest `0.005`, `HALF_UP` produces
`0.01` while banker's rounding produces `0.00` — silently passing compilation in both cases.

## Run Offline (Mode A — No Docker, Java, COBOL, or API Key Required)

Expected agreement (correct implementation):
```powershell
codevouch verify --config examples/rounding-half-up-vs-bankers/codevouch.yaml
```

Detect the deliberate banker's rounding bug:
```powershell
codevouch verify --config examples/rounding-half-up-vs-bankers/codevouch-buggy.yaml
```

Generate a standalone HTML report:
```powershell
codevouch verify --config examples/rounding-half-up-vs-bankers/codevouch-buggy.yaml --format html --output /tmp/rounding-report.html
```

## Expected Discrepancy

- `ROUND-001` (`exact = 0.005`): expected `0.01`, buggy actual `0.00` (`VALUE_MISMATCH`, off-by-`0.01` note)
- `ROUND-003` (`exact = 0.025`): expected `0.03`, buggy actual `0.02` (`VALUE_MISMATCH`, off-by-`0.01` note)
- `ROUND-002` (`exact = 0.015`): both give `0.02` — showing why insufficient test cases miss rounding bugs.

## Run Inside Isolated Docker Sandboxes (Mode B, Optional)

If Docker and the sandbox images are available (`docker compose build sandbox-cobol sandbox-java`):
```powershell
codevouch verify --config examples/rounding-half-up-vs-bankers/codevouch-buggy.yaml --mode sandbox
```
