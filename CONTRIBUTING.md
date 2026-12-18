# Contributing to CodeVouch

Thank you for your interest in contributing to CodeVouch. Every improvement—from new COBOL-to-Java examples and comparison rules to Windows compatibility and documentation fixes—helps make legacy modernisation verification more reliable.

## Development Setup

### Mode A (Zero-Cost Core Package, CLI & Offline Tests)

Requires Python 3.11+ (Windows PowerShell shown; adjust activation path on macOS/Linux):

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e ".[dev,web]"
```

Run the quick offline checks:

```powershell
codevouch doctor
codevouch verify --config examples/rounding-half-up-vs-bankers/codevouch.yaml
python -m pytest -q
python eval/ci_checks.py
python eval/check_links.py
```

No Docker, Java, GnuCOBOL, PostgreSQL, or AI API keys are required for standard tests.

### Full Web Stack (Optional)

Requires Docker Desktop with Compose:

```powershell
cp .env.example .env
docker compose up --build -d --wait
```

Frontend checks (Node 20+):

```powershell
cd frontend
npm ci
npm run typecheck
npm run build
```

## Branching & Pull Request Workflow

1. Fork the repository and create a branch from `main` (e.g., `feat/add-tax-example` or `fix/decimal-scale-note`).
2. Keep changes focused and backwards compatible.
3. **Do not** edit pinned upstream files under `samples/`, rewrite historical records under `reports/runs/final_remediation/` or `eval/RESULTS*.md`, or commit `.env` / API keys.
4. Run all applicable checks locally:
   - `python -m pytest -q`
   - `python eval/ci_checks.py`
   - `python eval/check_links.py`
   - `python -m backend.core.export_openapi --check` (if backend API schemas changed)
   - `cd frontend && npm run typecheck && npm run build` (if `frontend/` changed)
5. Open a pull request describing *what* changed, *why*, and exact test output. Avoid exaggerated terminology; report observed agreement on evaluated test cases.

## Valuable Contributions

- **New self-contained examples** under `examples/<name>/` (original MIT-licensed COBOL, `Correct.java`, deliberately buggy Java, `cases.json`, recorded outputs, `codevouch.yaml`, and README).
- **Comparison policy improvements** with positive and negative regression tests in `tests/test_codevouch_comparison.py`.
- **Windows / cross-platform path and encoding fixes**.
- **Report formatting improvements** preserving strict `html.escape` XSS safety.
- **Documentation improvements** checked by `eval/check_links.py`.
- **Comparison discrepancy reports** with minimal reproducible fixtures (expected vs actual, policy used, and source snippet).

## Code Style

- Follow `.editorconfig` (UTF-8, 4 spaces for Python, 2 spaces for TS/YAML/JSON, trailing newline).
- Python targets 3.11+ with type annotations and `ruff` line length 120.
- Use `decimal.Decimal` (never binary `float`) for monetary values.

## Review Process

Maintainers review pull requests for correctness, honesty of reported metrics, test coverage, security boundaries, and alignment with the project's wording policy (`eval/ci_checks.py`).
