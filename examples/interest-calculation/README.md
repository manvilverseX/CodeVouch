# Example 2: Interest Calculation & Statement-Date Sign Regression

Demonstrates simple account interest accrual (`ACT/365` and `30/360`) and reproduces the
statement-date discrepancy recorded in CodeVouch's README: when `last_stmt_date > as_of_date`,
an unsigned COBOL `PIC 9(...)` display field drops the minus sign, whereas a naive Java
translation using signed `BigDecimal` or `long` prints a leading `-`.

## Run Offline (Mode A)

```powershell
codevouch verify --config examples/interest-calculation/codevouch.yaml
codevouch verify --config examples/interest-calculation/codevouch-buggy.yaml
```
