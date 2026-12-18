# Example 3: Salary Calculation (Overtime & Decimal Truncation)

Original fictional payroll calculation illustrating `1.5x` overtime above 40 hours and
COBOL truncation (`COMPUTE` without `ROUNDED`) vs accidental rounding in Java.

```powershell
codevouch verify --config examples/salary-calculation/codevouch.yaml
codevouch verify --config examples/salary-calculation/codevouch-buggy.yaml
```
