# Changelog

All notable changes to CodeVouch are documented here. Format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## [0.2.0] — Unreleased (`feat/open-source-readiness`)

### Added
- Reusable standalone Python package `codevouch/` (`pydantic` + `pyyaml` core dependencies only; zero web/DB/AI SDK requirement).
- Public Python API: `verify()`, `verify_from_config()`, `compare_outputs()`, `load_config()`, `render_report()`.
- Command-line interface `codevouch` with commands `doctor`, `capabilities`, `validate-config`, `compare`, `verify`, `benchmark --replay`, and `report`, plus stable exit codes (`0`–`5`) and JSON-safe error envelopes.
- Versioned comparison policies: `strict-v2` (default, catches `%` differences as `FORMAT_MISMATCH`), `decimal-normalized`, and `legacy-v1` (historical C3 compatibility).
- Optional provider-agnostic AI adapter interface (`mock`, `gemini`, `openai`, `anthropic`) keeping `requested_model` and `resolved_model` distinct and requiring explicit `allow_data_sharing=True` for cloud calls.
- Safe standalone HTML, Markdown, JSON, and plain-text report renderers with strict `html.escape` XSS protection.
- Five original MIT-licensed offline examples under `examples/` (rounding `HALF_UP` vs `HALF_EVEN`, interest calculation with future statement-date sign regression, salary overtime & truncation, invoice `%` policy, and fixed-width account record).
- Modern `pyproject.toml` packaging with optional extras (`dev`, `test`, `web`, `gemini`, `openai`, `anthropic`, `all`).
- Documentation relative-link checker (`eval/check_links.py`), enhanced GitHub Actions CI (`package-build` clean-install job + offline example checks), and modular docs under `docs/`.
- Open-source community files: `AGENTS.md`, `CONTRIBUTING.md`, `CODE_OF_CONDUCT.md`, `SECURITY.md`, `ROADMAP.md`, `SUPPORT.md`, `.editorconfig`, PR template, and issue templates.

### Changed
- `POST /api/runs` now rejects `baseline="B0"` and `baseline="B1"` with HTTP `422 UNSUPPORTED_BASELINE_ARM` instead of silently labeling a full `B2` live run as `B0`/`B1`. `Run.tsx` disables `B0`/`B1` with clear `"benchmark CLI only"` text.
- Rewrote `README.md` for global open-source developers with clear Mode A / B / C separation.

### Preserved
- Historical `final_remediation` benchmark (`reports/runs/final_remediation/`, `eval/RESULTS_FINAL_REMEDIATION.md`), earlier suites, pinned MIT COBOL samples (`samples/`), MIT license, and Team Eternals attribution remain untouched.

## [0.1.0] — 2026-12-14 (CODERED '26 Round 2 Freeze)

- End-to-end 3-stage COBOL-to-Java verification pipeline (`VALENGN`, `INTCALC`), Docker sandboxes (`sandbox-cobol`, `sandbox-java`), SHA-256 tamper-evident audit ledger, bounded 3-attempt repair loop with rollback, multi-unit `ChangeUnit` review, Next.js Chain-of-Custody UI, offline benchmark replay, and `fixtures_v2/` tooling.
