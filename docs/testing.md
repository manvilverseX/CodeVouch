# Testing

All ordinary automated tests run offline with zero API calls or charges.

## Test Suites

| Path | Covers | Marker |
| :--- | :--- | :--- |
| `tests/` | `codevouch` comparison, policies, config safety, XSS-safe reports, CLI, exit codes, offline examples, provider contracts, non-B2 API rejection | `offline`, `integration`, `provider` |
| `backend/tests/` | FastAPI lifecycle, contracts, copybook parser, clock pinning, rounding oracle, C3 `semantic_diff`, repair loop, `ChangeUnit` splitting, audit hash chain | — |
| `eval/tests/` | Benchmark replay, adjudication `--pairs`, `manual_check`, `acceptance.jsonl`, artifact isolation, `vertex_smoke` | — |

## Standard Commands

```powershell
python -m pytest -q
python -m pytest tests/ -v
python eval/ci_checks.py
python eval/check_links.py
python -m backend.core.export_openapi --check
```

Frontend verification:

```powershell
cd frontend
npm ci
npm run typecheck
npm run build
```

Docker-dependent sandbox verification (requires running Docker Compose):

```powershell
docker compose up --build -d --wait
docker compose exec backend python -m eval.mutation --module INTCALC --run-id local --runs-dir /tmp/mutation
```

## Skipping Notes

In minimal host environments without `google-genai`, two backend tests (`test_gemini_client.py` and `test_run_lifecycle.py` live SDK paths) are skipped automatically.
