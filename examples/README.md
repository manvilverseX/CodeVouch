# CodeVouch Examples

Original, MIT-licensed examples demonstrating behavioural discrepancies that compile cleanly
yet change outputs. Every example runs offline in **Mode A** with zero Docker, Java, COBOL,
or AI API key requirements.

| Example | Concept | Passing Config | Discrepancy Config |
| :--- | :--- | :--- | :--- |
| [rounding-half-up-vs-bankers](rounding-half-up-vs-bankers/README.md) | `ROUNDED` (`HALF_UP`) vs `HALF_EVEN` on `.xx5` | `codevouch.yaml` | `codevouch-buggy.yaml` |
| [interest-calculation](interest-calculation/README.md) | Future statement-date sign suppression regression | `codevouch.yaml` | `codevouch-buggy.yaml` |
| [salary-calculation](salary-calculation/README.md) | Overtime & COBOL truncation (`DOWN`) vs `HALF_UP` | `codevouch.yaml` | `codevouch-buggy.yaml` |
| [invoice-totals](invoice-totals/README.md) | `%` symbol under `strict-v2` vs `legacy-v1` | `--policy legacy-v1` | `codevouch-percent.yaml` |
| [fixed-width-account-record](fixed-width-account-record/README.md) | `PIC X(n)` trailing spaces & `PIC 9(n)` zero padding | `codevouch.yaml` | `codevouch-buggy.yaml` |
