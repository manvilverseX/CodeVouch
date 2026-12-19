# Roadmap

CodeVouch is currently in **alpha (`0.2.x`)**. Priorities reflect real engineering gaps rather than promised dates.

## Near-Term (Core Open-Source Usability)

- **Broader custom COBOL batch support:** Support `args[0]`/`args[1]` file I/O in the local runner alongside stdin/stdout, plus automatic copybook discovery.
- **Expanded regression & example suite:** Tax-bracket arithmetic, inventory valuation, multi-date leap-year boundaries, numeric overflow, and invalid-input examples.
- **Live multi-provider verification:** Run authorized live smoke checks for `openai` and `anthropic` adapters (currently tested via mocks only) and Vertex AI (`eval/vertex_smoke.py`).
- **Second-annotator C6 ground truth:** Complete blind two-person rule annotations for `VALENGN` and `INTCALC` (`docs/HUMAN_TASKS.md`) so Stage 1 rule precision/recall can be reported honestly.

## Mid-Term (Hardening & Adoption)

- **Frontend framework upgrade:** Migrate `frontend/` from Next.js 14 / React 18 to a supported Next.js major version while preserving Monaco, Three.js/R3F, and Chain-of-Custody screens.
- **Richer Docker-backed CLI mode:** Allow `codevouch verify --mode sandbox` to run custom COBOL/Java pairs inside isolated containers rather than host compilers.
- **PyPI publication (maintainer decision):** Once `0.2.x` receives independent review, optionally publish `codevouch` (unoccupied on PyPI as of 2026-12-19) with provenance attestation.
- **Live `fixtures_v2` benchmark:** Record a fresh `N=5` live suite on `fixtures_v2/` (`20+20` cases) using `gemini-3.5-flash-lite` and compare separately from historical `final_remediation`.

## Long-Term (Framework Direction)

- Additional legacy/target language adapters behind the existing `codevouch.execution` and `codevouch.comparison` contracts (e.g., RPG/PL-I/legacy SQL batch checks) only after the COBOL-to-Java core has strong external feedback.
- Improved COBOL-to-Java line traceability distinguishing compiler-backed mappings from heuristic paragraph matching.
