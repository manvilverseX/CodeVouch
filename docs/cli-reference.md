# CLI Reference

Entry point: `codevouch` (or `python -m codevouch.cli`).

## Exit Codes

| Code | Name | Meaning |
| ---: | :--- | :--- |
| `0` | `SUCCESS` | Command succeeded / all evaluated cases matched |
| `1` | `MISMATCH` | Legitimate behavioural discrepancy (or inconclusive result) |
| `2` | `INVALID_CONFIG` | Invalid arguments, config error, missing file, or empty test suite |
| `3` | `EXECUTION_ERROR` | Compilation error, runtime failure, or timeout |
| `4` | `UNSUPPORTED` | Unsupported language, dialect, or mode |
| `5` | `INTERNAL_ERROR` | Unexpected internal error |

A behavioural mismatch (`1`) is intentionally distinct from compilation/infrastructure errors (`3`). When `--format json` is supplied, stdout remains parseable JSON even on errors.

## Commands

### `codevouch --version`
Prints package version (e.g., `codevouch 0.2.0`).

### `codevouch doctor [--format text|json]`
Inspects Python version, Mode A dependencies, Docker daemon & sandbox image readiness (`codevouch-sandbox-cobol`, `codevouch-sandbox-java`), and optional AI SDKs.

### `codevouch capabilities [--format text|json]`
Displays the explicit supported/unsupported COBOL, Java, policy, and provider matrix.

### `codevouch validate-config <path> [--format text|json]`
Validates a declarative `codevouch.yaml` or JSON configuration file without executing programs.

### `codevouch compare --expected <file> --actual <file> [--policy <name>] [--name <label>] [--format text|json|markdown|html] [--output <file>]`
Mode A comparison of recorded expected vs actual JSON or plain-text files.

### `codevouch verify --config <codevouch.yaml> [--mode offline|sandbox|local] [--policy <name>] [--format text|json|markdown|html] [--output <file>]`
Runs verification declaratively from `codevouch.yaml`. `offline` compares recorded outputs (`mode="offline"`). `sandbox` (`local` aliases `sandbox`) compiles and runs both programs inside isolated ephemeral Docker containers (`mode="sandbox"`, never on the host).

### `codevouch benchmark --replay [--runs-dir <dir>] [--format text|json|markdown] [--output <file>]`
Recomputes historical benchmark tables strictly offline from JSONL files. Refuses live runs in the zero-cost CLI.

### `codevouch report --input <result.json> --format text|json|markdown|html [--output <file>]`
Renders a report from a previously saved `VerificationResult` JSON file.
