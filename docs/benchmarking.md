# Benchmarking & Reproducibility

CodeVouch keeps **historical evidence** separate from **new evaluations**:

- **Historical suite (`reports/runs/final_remediation/`, `eval/RESULTS_FINAL_REMEDIATION.md`):** Immutable 30-run benchmark (`N=5 × 3 arms × 2 modules`) evaluated under historical C3 `legacy-v1` rules.
- **New fixture suite (`fixtures_v2/`):** 20+20 COBOL-checked cases (`10 repair + 10 heldout` per module) awaiting a fresh live suite under `gemini-3.5-flash-lite`.
- **Earlier suites:** Preserved in [`BENCHMARK_HISTORY.md`](BENCHMARK_HISTORY.md).

## Four Distinct Operations (Never Conflate Them)

1. **Replay stored results (offline, $0):**
   ```powershell
   codevouch benchmark --replay --runs-dir reports/runs/final_remediation
   ```
2. **Re-execute programs (Mode B, $0):** Runs compiled COBOL/Java binaries on inputs without calling an AI model.
3. **Run mocked provider tests (offline, $0):** Uses canned replies (`is_mock=True`) for CI and unit tests.
4. **Re-run live AI translations (Mode C, paid):** Explicit opt-in only via `python -m eval.run_benchmark --live ...`.

## Human-Accepted Parity

`eval/acceptance.py` stores reviewer acceptance records in `<runs-dir>/acceptance.jsonl` (bound to Java artifact SHA-256) and reports accepted-run parity separately via:

```powershell
python -m eval.run_benchmark --replay --runs-dir <dir> --human-acceptance
```
