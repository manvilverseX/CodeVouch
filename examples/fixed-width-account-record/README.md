# Example 5: Fixed-Width Account Record

Illustrates `PIC X(10)` trailing-space padding and `PIC 9(6)` leading-zero formatting.
Under `strict-v2`, dropped padding or missing zeros fail as `FORMAT_MISMATCH` (`record_width: 20`).

```powershell
codevouch verify --config examples/fixed-width-account-record/codevouch.yaml
codevouch verify --config examples/fixed-width-account-record/codevouch-buggy.yaml
```
