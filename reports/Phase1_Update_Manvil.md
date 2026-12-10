# Phase 1 Update — Manvil (Team Lead & Core Backend)

## Commit SHA
- Latest infra commit: `6854cee`
- Prior Phase 1 commits on `feat/manvil-phase1`: `154f31a`, `52066a3`, `c734852`

## Files changed
- `backend/requirements.txt`
- `backend/core/contracts.py`
- `backend/core/gemini_client.py`
- `backend/core/app.py`
- `backend/core/dev_ui.html`
- `backend/Dockerfile`
- `docker-compose.yml`
- `backend/tests/test_contracts.py`
- `backend/tests/test_gemini_client.py`
- `backend/tests/test_api.py`

## Contracts touched
- Created initial `C1–C16` schemas, enums, ID regexes, `ErrorEnvelope`, and API DTOs in `backend/core/contracts.py`.
- Exposed 22 schemas via `/openapi.json`.

## Tests + real output
- `pytest backend/tests/ -v`: 12 passed (`test_contracts.py`, `test_gemini_client.py`, `test_api.py`).
- Banned-word grep: 0 matches.
- `docker.sock` grep on `docker-compose.yml`: 0 matches.
- YAML validation (`yaml.safe_load`) of `docker-compose.yml`: 5 services (`db`, `backend`, `frontend`, `sandbox-cobol`, `sandbox-java`) and 2 networks (`app-net`, `sandbox-net`).
- Live `uvicorn` HTTP smoke test:
  - `GET /api/health` -> `200` (`{'status': 'ok', 'app_env': 'dev', 'version': '0.1.0', 'services': {'api': 'ok'}}`)
  - `GET /openapi.json` -> `200` (OpenAPI `3.1.0`, `22` schemas)
  - `GET /dev-ui` -> `200` in `APP_ENV=dev`, `404` in `APP_ENV=demo`
  - `POST /api/runs` for `VALENGN` -> `201` (`pending`)

## Known failures
- Docker Desktop / `docker.exe` is not installed on the local Windows workstation yet, so `docker compose up -d --build` has not been executed locally.
- `backend/core/app.py` currently uses an in-memory Phase 1 run store until Suhas's Alembic DB layer is wired in Phase 2.

## Open CONTRACT QUESTIONs
None

## Entry state for next phase
- Branch `feat/manvil-phase1` is ready to open a PR and merge into `main` first for contracts-first sync.
- Install Docker Desktop and run `docker compose up -d --build` to verify live `backend` + `db` container boot.
- Cut `feat/manvil-phase2` from updated `main` after teammates' Phase 1 PRs are reviewed and merged.
