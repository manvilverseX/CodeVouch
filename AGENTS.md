# AGENTS.md — Repository Guide for Coding Agents

## Purpose & Architecture

CodeVouch is a behavioural verification framework for AI-generated legacy software modernisation (currently COBOL → Java).

- `codevouch/` — Reusable standalone Python package (`pydantic` + `pyyaml` only):
  - `comparison/` — Deterministic LLM-free comparison engine & versioned policies (`strict-v2` default, `decimal-normalized`, `legacy-v1`)
  - `verification/` — Public `verify()`, `verify_from_config()`, `compare_outputs()` API
  - `execution/` — Mode A (offline recorded outputs) & Mode B (hardened Docker sandbox runner; never executes user code on the host)
  - `reporting/` — JSON, text, Markdown, and XSS-escaped standalone HTML renderers
  - `providers/` — Optional AI adapters (`mock`, `gemini`, `openai`, `anthropic`) requiring explicit `allow_data_sharing=True`
  - `evaluation/` — Capability matrix and offline benchmark replay
  - `cli.py` — `codevouch` CLI with stable exit codes (`0` match, `1` mismatch, `2` config error, `3` execution error, `4` unsupported, `5` internal error)
- `backend/` — FastAPI + SQLAlchemy + Alembic orchestrator & isolated GnuCOBOL/Java Docker sandboxes
- `frontend/` — Next.js 14 + TypeScript + Monaco web UI
- `eval/` — Protocol, benchmark replay, CI checks (`ci_checks.py`, `check_links.py`), ground truth, mutation testing
- `examples/` — 5 original MIT-licensed COBOL/Java examples runnable offline in Mode A
- `fixtures/` & `fixtures_v2/` — Canonical test inputs & frozen repair/held-out splits
- `samples/` — Read-only MIT COBOL benchmark sources (SHA-256 verified in CI)

## Standard Commands (PowerShell & Bash)

- Unit + integration tests (no API keys required): `python -m pytest -q`
- Policy, sample SHA-256 & secret checks: `python eval/ci_checks.py`
- Documentation link check: `python eval/check_links.py`
- OpenAPI snapshot check: `python -m backend.core.export_openapi --check`
- Offline benchmark replay: `python -m eval.run_benchmark --replay --runs-dir reports/runs/final_remediation`
- Offline CLI smoke: `python -m codevouch.cli verify --config examples/rounding-half-up-vs-bankers/codevouch.yaml`
- Frontend checks: `cd frontend && npm ci && npm run typecheck && npm run build`

## Hard Invariants (Do Not Break)

1. **Never modify `samples/`** (SHA-256 verified by `eval/ci_checks.py`).
2. **Never rewrite historical benchmark evidence** (`reports/runs/final_remediation/`, `eval/RESULTS*.md`, `fixtures/` splits).
3. **Zero over-claiming / banned terms** checked by `eval/ci_checks.py`. Use accurate language such as "behavioural agreement on the evaluated test cases".
4. **Never commit secrets, `.env`, API keys, or private notes** (`.codevouch-review/` is locally excluded).
5. **Exact `Decimal` math only** for monetary/numeric fields (never binary floats in canonical fixtures).
6. **Never make paid AI calls or push directly to `main`** without explicit maintainer instruction.
7. **Keep core `codevouch/` free of hard dependencies on `backend/`, `fastapi`, `sqlalchemy`, or AI SDKs** so the standalone wheel installs cleanly outside the repository.
8. **Respect `strict-v2` vs `legacy-v1` policy separation:** new evaluations use `strict-v2` (catching `%` differences); historical replay uses `legacy-v1`.
9. **Live web runs accept `B2` only** (do not reintroduce fake `B0`/`B1` labels on `POST /api/runs`).
10. **Human review integrity:** keep `requested_model` and `resolved_model` separate; never fabricate human ground-truth labels or mock metrics as live measurements.

## Git & Contribution Conventions

- Branch from current default branch (never force-push or rewrite history).
- Keep commits cohesive and reviewable.
- Run `pytest -q`, `eval/ci_checks.py`, and `eval/check_links.py` before opening a pull request.
