# Custom Programs & Support Matrix

Developers can verify custom batch COBOL/Java pairs declaratively via `codevouch.yaml` without editing backend code.

## Configuration Schema (`version: 1`)

```yaml
version: 1
name: my-batch-program
mode: offline          # or "sandbox" ("local" aliases "sandbox"; requires Docker sandbox images)
original:
  language: cobol
  source: ./original.cbl
  copybooks: []        # optional list of copybook paths
  recorded_output: ./expected.json
translated:
  language: java
  source: ./Translated.java
  recorded_output: ./actual.json
fixtures: ./cases.json
comparison: strict-v2  # or inline object overriding strict-v2 defaults
timeout_s: 15
compile_timeout_s: 60
report:
  format: json
```

### Security Rules

- Declarative data only: keys such as `command`, `cmd`, `shell`, `exec`, `script`, and `run` are rejected (`FORBIDDEN_CONFIG_KEY`).
- Relative paths escaping the config directory are rejected (`PATH_TRAVERSAL_REJECTED`).
- File size caps protect against accidental huge inputs.
- Binary floats in local-execution JSON fixtures are rejected; use decimal strings.

## Support Matrix

| Feature | Status | Notes |
| :--- | :--- | :--- |
| Batch stdin/stdout COBOL (GnuCOBOL) | Supported | Free- and fixed-format fallback |
| Single-file batch Java (OpenJDK 17+) | Supported | Compiled in isolated temp dir |
| Copybooks (`PIC X`, `9`, `S9V9`, `COMP-3`) | Supported subset | See `backend/sandboxes/copybook_parser.py` |
| Decimal / date / fixed-width comparison | Supported | Exact `Decimal` math |
| CICS / IMS / DB2 / EXEC SQL | Unsupported | Rejected honestly |
| VSAM random I/O / JCL / SORT utilities | Unsupported | Not in GnuCOBOL local runner |
| Arbitrary public code execution | Disabled | Custom code runs locally only |

Run `codevouch capabilities` to inspect this matrix programmatically.
