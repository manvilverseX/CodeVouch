## Summary

<!-- Briefly describe what changed and why. -->

## Type of Change

- [ ] Bug fix
- [ ] New feature / example
- [ ] Refactoring
- [ ] Documentation / CI

## Verification

- [ ] `python -m pytest -q`
- [ ] `python eval/ci_checks.py`
- [ ] `python eval/check_links.py`
- [ ] `python -m backend.core.export_openapi --check` (if API schemas changed)
- [ ] `cd frontend && npm run typecheck && npm run build` (if frontend changed)

## Safety & Evidence Checklist

- [ ] No secrets, `.env`, or API keys committed
- [ ] `samples/` and historical benchmark outputs (`reports/runs/final_remediation/`, `eval/RESULTS*.md`) left untouched
- [ ] Claims describe evaluated test cases accurately without overstating equivalence
