# Architecture

CodeVouch separates **deterministic behavioural verification** (`codevouch/`) from **optional AI generation** (`codevouch/providers/` & `backend/stages/`) and the **web application** (`frontend/` + `backend/`).

```mermaid
flowchart LR
  subgraph Core["codevouch/ (Standalone Python Package)"]
    CFG["config.py (declarative YAML/JSON)"]
    EX_A["execution/offline.py (Mode A)"]
    EX_B["execution/docker_runner.py (Mode B sandbox)"]
    CMP["comparison/engine.py (strict-v2 / legacy-v1)"]
    REP["reporting/renderers.py (JSON / MD / HTML)"]
    PRV["providers/ (Mock / Gemini / OpenAI / Anthropic)"]
    CLI["cli.py & verify() API"]
  end

  subgraph Web["Optional Full-Stack Web App (Docker Compose)"]
    FE["Next.js 14 Frontend (:3000)"]
    BE["FastAPI Backend (:8000)"]
    DB["PostgreSQL 16 (SHA-256 Ledger)"]
    CB["sandbox-cobol (GnuCOBOL)"]
    JV["sandbox-java (OpenJDK 17 + PIT)"]
  end

  CLI --> CFG --> EX_A & EX_B --> CMP --> REP
  PRV -. optional generation .-> BE
  FE --> BE --> DB
  BE --> CB & JV
```

## Key Directories

- `codevouch/` — Lightweight reusable verification package (`pydantic` + `pyyaml` core dependencies only).
- `backend/core/` — FastAPI app, contracts (`C1`–`C16`), Gemini client, sandbox HTTP client, evidence persistence.
- `backend/stages/` — Stage 1 rule extraction, Stage 2 COBOL oracle checks, Stage 3 translation, repair loop, `ChangeUnit` paragraph splitter.
- `backend/sandboxes/` — GnuCOBOL/Java runners, copybook parser, clock pinning, rounding oracle, C3 `semantic_diff`, trace mapper.
- `backend/audit/` — SQLAlchemy/Alembic single migration chain (`0001` → `0002`) and SHA-256 hash chain ledger.
- `eval/` — Evaluation protocol, offline replay, mutation testing, human-task CLIs, CI guardrails (`ci_checks.py`, `check_links.py`).
- `examples/` — Five original MIT-licensed COBOL/Java examples runnable offline.
- `samples/` — Read-only MIT COBOL benchmark programs (SHA-256 pinned).
- `frontend/` — Next.js 14 Chain-of-Custody reviewer UI.
