# Example 4: Invoice Totals & Strict `%` Symbol Policy

Demonstrates fictional multi-line invoice totals and shows the difference between:

- `strict-v2` (default): flags `"8.25%"` vs `"8.25"` as `FORMAT_MISMATCH`
- `legacy-v1`: historical compatibility mode where `%` after a numeric rate is ignored

```powershell
# Flags the extra '%' symbol as FORMAT_MISMATCH (exit code 1)
codevouch verify --config examples/invoice-totals/codevouch-percent.yaml --policy strict-v2

# Ignores '%' under legacy-v1 compatibility policy (exit code 0)
codevouch verify --config examples/invoice-totals/codevouch-percent.yaml --policy legacy-v1
```
