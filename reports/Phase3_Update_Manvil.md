# Phase 3 Update — Manvil (Team Lead & Core Backend)

## Commit SHA
- **Merged main SHA:** `236b773 Merge pull request #3 from manvilverseX/feat/manvil-phase2`
- **Feature branch:** `feat/manvil-phase3` (base `main` SHA `236b773`)

## Files changed
- `backend/core/app.py`
- `backend/core/contracts.py`
- `backend/core/prompt_guard.py`
- `backend/stages/stage1_rules.py`
- `backend/stages/stage3_translate.py`
- `backend/stages/repair_loop.py`
- `backend/tests/test_prompt_guard.py`
- `backend/tests/test_repair_loop.py`
- `backend/tests/test_intcalc_stages.py`
- `reports/Phase3_Update_Manvil.md`

## Contracts touched
- Additive `enable_repair: bool = False` on `RunExecuteRequest` in `backend/core/contracts.py` (verified in `/openapi.json`).
- `injection_flags` logged in `stage1_completed` audit events.

## Tests + real output
- `pytest -v`: `39 passed, 1 warning in 2.91s`
- `eval/ci_checks.py`: all 3 passed (`Banned-word policy check`, `Pinned samples SHA-256 check`, `Secret scan`)
- OpenAPI check: `openapi_ok: True` (`RunExecuteRequest` with `enable_repair` present)

## Known failures
- Bhuvan's and Swarna's Phase 1 PRs are not yet merged into `main`, so `C1` sandbox execution is verified via mocked `SandboxClient` in `pytest` until Bhuvan merges.

## Open CONTRACT QUESTIONs
None

## Entry state for next phase
- `feat/manvil-phase3` adds Prompt-Injection Guard (`C12`), Bounded Repair Loop (`C15`, max 3 attempts on `split == "repair"` only, revert on regression), and Stage 1/3 tuning for `INTCALC.cbl` (`ACT/360`, `ACT/365`, `30/360`, `ROUNDED` vs truncation, `:355-357` comment contradiction, plain-English rules skipping boilerplate).
- Ready for Phase 4 (`feat/manvil-phase4`): integration QA, `README.md`, and fresh-clone verification once teammates merge.
