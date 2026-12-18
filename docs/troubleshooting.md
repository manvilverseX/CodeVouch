# Troubleshooting

## Windows PowerShell: `python` opens Microsoft Store
Use the virtual environment executable explicitly:
```powershell
.\.venv\Scripts\python.exe -m codevouch.cli doctor
```

## `codevouch doctor` shows `Mode B (COBOL): not found on PATH`
Normal on Windows machines without GnuCOBOL installed locally. Mode A (`compare`, offline `verify`, `report`, `benchmark --replay`) needs no compilers. For Mode B COBOL execution on Windows, use Docker Compose (`docker compose up --build -d --wait`).

## `codevouch compare` exits with code `1`
Exit code `1` means the comparison ran cleanly and found a legitimate behavioural discrepancy (`VALUE_MISMATCH`, `FORMAT_MISMATCH`, `MISSING_FIELD`, `EXTRA_FIELD`, or `INCONCLUSIVE`). Infrastructure/config errors exit `2`–`5`.

## `POST /api/runs` returns `422 UNSUPPORTED_BASELINE_ARM`
Live web runs execute the `B2` CodeVouch pipeline only. Use `python -m eval.run_benchmark --live --arms B0 B1 B2` for multi-arm baseline experiments.

## Docker Compose port already in use
Check ports `3000` and `8000`, or override `BACKEND_PORT` / `FRONTEND_PORT` in `.env`.
